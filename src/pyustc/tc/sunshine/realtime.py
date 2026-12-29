"""阳光跑实时数据推送监听模块 (Socket.IO over WebSocket).

阳光跑进行中页面的实时点位、用时、总里程与有效里程并非来自普通 REST 轮询,
而是由服务端通过 Socket.IO 通道主动推送:

- 连接地址: ``wss://tc.ustc.edu.cn/sunshine/socket/``
- Query 参数: ``EIO=4&transport=websocket&clientType=student_h5&userId=<内部用户ID>&token=<sunshine JWT>``
- 客户端连接命名空间: 发送 Engine.IO/Socket.IO 包 ``40``
- 服务端推送事件:
    - ``student_running_data``: 实时跑步数据 (点位、里程、有效里程、用时等)
    - ``student_running_violation``: 实时违规提醒
    - ``student_running_end``: 跑步结束推送

本模块仅使用 Python 标准库实现最小 WebSocket 客户端与 Engine.IO v4 协议,
不引入额外第三方依赖.
"""

import asyncio
import base64
import json
import os
import ssl
import struct
from collections.abc import AsyncIterator
from contextlib import suppress
from dataclasses import dataclass
from types import TracebackType
from typing import Any, Literal, Self, cast
from urllib.parse import urlencode, urlparse

from pyustc._url import root_url
from pyustc.tc.core.client import TCClient

EVENT_RUNNING_DATA = "student_running_data"
EVENT_RUNNING_END = "student_running_end"
EVENT_RUNNING_VIOLATION = "student_running_violation"

_EVENT_KIND_MAP: dict[str, str] = {
    EVENT_RUNNING_DATA: "running_data",
    EVENT_RUNNING_END: "end",
    EVENT_RUNNING_VIOLATION: "violation",
}


@dataclass(frozen=True)
class RunningRealtimeEvent:
    """阳光跑实时推送事件.

    Attributes:
        kind: 事件类别: ``"running_data"`` (实时数据)、``"end"`` (结束通知)、``"violation"`` (违规提醒)
        name: 原始 Socket.IO 事件名 (如 ``student_running_data``)
        data: 服务端推送的原始数据字典
    """

    kind: Literal["running_data", "end", "violation"]
    name: str
    data: dict[str, Any]


class _WebSocketStream:
    """基于 asyncio 标准库的最小 RFC 6455 文本帧客户端 (仅用于内网/校园可信服务端)."""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self._reader = reader
        self._writer = writer
        self._buffer = bytearray()

    @classmethod
    async def connect(
        cls,
        host: str,
        port: int,
        path_qs: str,
        deadline: float | None = 15.0,
    ) -> "_WebSocketStream":
        ctx = ssl.create_default_context()
        async with asyncio.timeout(deadline):
            reader, writer = await asyncio.open_connection(
                host, port, ssl=ctx, server_hostname=host
            )
            key = base64.b64encode(os.urandom(16)).decode()
            req = (
                f"GET {path_qs} HTTP/1.1\r\n"
                f"Host: {host}\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\n"
                "Sec-WebSocket-Version: 13\r\n"
                "User-Agent: pyustc-tc\r\n\r\n"
            ).encode()
            writer.write(req)
            await writer.drain()

            raw = b""
            while b"\r\n\r\n" not in raw:
                chunk = await reader.read(1024)
                if not chunk:
                    writer.close()
                    raise ConnectionError("WebSocket 握手提前关闭连接")
                raw += chunk
        head, rest = raw.split(b"\r\n\r\n", 1)
        status_line = head.split(b"\r\n", 1)[0].decode("latin-1", errors="replace")
        if " 101 " not in f" {status_line} ":
            writer.close()
            raise ConnectionError(f"WebSocket 握手失败: {status_line}")

        stream = cls(reader, writer)
        stream._buffer.extend(rest)
        return stream

    async def _read_exact(self, n: int) -> bytes:
        while len(self._buffer) < n:
            chunk = await self._reader.read(65536)
            if not chunk:
                raise EOFError("WebSocket 连接已断开")
            self._buffer.extend(chunk)
        out = bytes(self._buffer[:n])
        del self._buffer[:n]
        return out

    async def send_text(self, text: str) -> None:
        payload = text.encode("utf-8")
        mask = os.urandom(4)
        n = len(payload)
        header = bytearray([0x81])
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header += struct.pack(">H", n)
        else:
            header.append(0x80 | 127)
            header += struct.pack(">Q", n)
        header += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self._writer.write(bytes(header) + masked)
        await self._writer.drain()

    async def recv_text(self, deadline: float | None = None) -> str:
        async def _read() -> str:
            fragments = bytearray()
            while True:
                b1, b2 = await self._read_exact(2)
                fin = bool(b1 & 0x80)
                opcode = b1 & 0x0F
                n = b2 & 0x7F
                if n == 126:
                    n = struct.unpack(">H", await self._read_exact(2))[0]
                elif n == 127:
                    n = struct.unpack(">Q", await self._read_exact(8))[0]
                mask = await self._read_exact(4) if (b2 & 0x80) else None
                payload = await self._read_exact(n)
                if mask:
                    payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))

                if opcode == 0x8:  # close frame
                    raise EOFError("收到 WebSocket close 帧")
                if opcode == 0x9:  # ping frame -> pong
                    await self._send_control(0xA, payload)
                    continue
                if opcode == 0xA:  # pong frame
                    continue
                fragments.extend(payload)
                if fin:
                    return fragments.decode("utf-8", errors="replace")

        if deadline is not None:
            async with asyncio.timeout(deadline):
                return await _read()
        return await _read()

    async def _send_control(self, opcode: int, payload: bytes) -> None:
        mask = os.urandom(4)
        header = bytes([0x80 | opcode, 0x80 | len(payload)]) + mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self._writer.write(header + masked)
        await self._writer.drain()

    async def aclose(self) -> None:
        with suppress(Exception):
            await self._send_control(0x8, b"")
        self._writer.close()
        with suppress(Exception):
            await self._writer.wait_closed()


class RunningRealtime:
    """阳光跑实时推送监听器.

    用法示例::

        async with await TCClient.create(cas_client, "sunshine") as client:
            async with RunningRealtime(client) as rt:
                async for event in rt.listen():
                    if event.kind == "running_data":
                        print(event.data)

    Args:
        client: 已配置 sunshine_token 的 TCClient
        ping_timeout: 读帧超时秒数 (兼作心跳检测超时, 默认 90 秒)
    """

    def __init__(self, client: TCClient, ping_timeout: float = 90.0) -> None:
        self._client = client
        self._ping_timeout = ping_timeout
        self._ws: _WebSocketStream | None = None

    async def __aenter__(self) -> Self:
        await self.connect()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None = None,
        exc_value: BaseException | None = None,
        traceback: TracebackType | None = None,
    ) -> None:
        await self.aclose()

    async def connect(self) -> None:
        """连接 Socket.IO 通道并加入 ``/`` 命名空间."""
        token = self._client.token_for("sunshine")
        # 从登录信息拿内部 userId (与前端 query 中一致)
        info = await self._client.post("/sunshine/user/getLoginUserInfo", {})
        data = info.get("data")
        user_id = ""
        if isinstance(data, dict):
            data_map = cast(dict[str, Any], data)
            raw_uid = data_map.get("userId") or data_map.get("studentId")
            if raw_uid is not None:
                user_id = str(raw_uid)

        url = root_url["tc"]
        parsed = urlparse(url)
        host = parsed.hostname or "tc.ustc.edu.cn"
        port = parsed.port or 443
        qs = urlencode(
            {
                "EIO": 4,
                "transport": "websocket",
                "clientType": "student_h5",
                "userId": user_id,
                "token": token,
            }
        )
        ws = await _WebSocketStream.connect(host, port, f"/sunshine/socket/?{qs}")
        try:
            # Engine.IO 首帧: 0{"sid": ...}
            open_frame = await ws.recv_text(deadline=15.0)
            if not open_frame.startswith("0"):
                raise ConnectionError(f"Engine.IO 握手帧异常: {open_frame[:100]}")
            # Socket.IO 加入命名空间 '/'
            await ws.send_text("40")
            self._ws = ws
        except Exception:
            await ws.aclose()
            raise

    async def aclose(self) -> None:
        """关闭实时连接."""
        if self._ws is not None:
            await self._ws.aclose()
            self._ws = None

    async def listen(self) -> AsyncIterator[RunningRealtimeEvent]:
        """持续监听并产出服务端推送的实时事件.

        Yields:
            RunningRealtimeEvent: 仅产出 ``running_data``、``violation``、``end`` 三类事件;
                心跳、握手确认等非业务帧自动处理并跳过。

        Raises:
            RuntimeError: 未调用 ``connect`` 时使用
        """
        if self._ws is None:
            raise RuntimeError("请先调用 await rt.connect() 或使用 async with")

        while True:
            msg = await self._ws.recv_text(deadline=self._ping_timeout)
            # Engine.IO 心跳 ping (服务端发 2 或客户端发 2 服务端回 3)
            if msg == "2":
                await self._ws.send_text("3")
                continue
            if msg in ("3", "40", "41"):
                continue
            # Socket.IO 事件帧: 42["event_name", payload]
            # 也兼容带命名空间前缀的形式 42/[...] 或 42/{"sid":...}[...]
            if not msg.startswith("4"):
                continue
            bracket_idx = msg.find("[")
            if bracket_idx < 0:
                continue
            try:
                parsed_obj = cast(object, json.loads(msg[bracket_idx:]))
            except json.JSONDecodeError:
                continue
            if not isinstance(parsed_obj, list):
                continue
            arr = cast(list[object], parsed_obj)
            if not arr:
                continue
            event_name = str(arr[0])
            kind_str = _EVENT_KIND_MAP.get(event_name)
            if kind_str is None:
                continue
            payload: dict[str, Any] = {}
            if len(arr) >= 2 and isinstance(arr[1], dict):
                payload = cast(dict[str, Any], arr[1])
            elif len(arr) >= 2:
                payload = {"value": arr[1]}

            kind: Literal["running_data", "end", "violation"]
            if kind_str == "running_data":
                kind = "running_data"
            elif kind_str == "end":
                kind = "end"
            else:
                kind = "violation"
            yield RunningRealtimeEvent(kind=kind, name=event_name, data=payload)
