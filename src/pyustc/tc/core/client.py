"""
TC 平台 API 客户端
==================

tc.ustc.edu.cn(科大讯飞 SPE 体育平台)底层请求封装.

- sunshine(阳光跑)与 fitness(体质测试)分别签发独立的 SPE-TOKEN JWT, 不可交叉使用;
  本客户端按请求路径所属子系统自动选择对应 token.
- 除文件下载外数据接口均为 POST JSON, 响应信封统一为 {code, message, data},
  成功时信封内 code 为 200(HTTP 状态码恒为 200).
- 使用 httpx.AsyncClient, 支持异步上下文管理器与自定义 transport(便于离线测试).
"""

from enum import StrEnum
from types import TracebackType
from typing import Any, Self, cast

from httpx import AsyncBaseTransport, AsyncClient, Response

from pyustc._url import root_url
from pyustc.cas import CASClient


class Subsystem(StrEnum):
    """TC 平台的两个学生子系统."""

    SUNSHINE = "sunshine"
    FITNESS = "fitness"


class TCClient:
    """TC 平台 API 客户端

    Args:
        token: 单个子系统的 SPE-TOKEN JWT(同时作为 sunshine 与 fitness 的默认 token,
            仅在两者之一有独立 token 时传入更方便)
        sunshine_token: 阳光跑子系统的 SPE-TOKEN JWT
        fitness_token: 体质测试子系统的 SPE-TOKEN JWT
        transport: 可选 httpx 传输层(如 httpx.MockTransport 用于测试)

    Notes:
        推荐通过 :meth:`TCClient.create` 用已登录的 ``CASClient`` 获取同时包含
        两个子系统 token 的客户端.
    """

    def __init__(
        self,
        token: str = "",
        *,
        sunshine_token: str = "",
        fitness_token: str = "",
        transport: AsyncBaseTransport | None = None,
    ) -> None:
        self.sunshine_token = sunshine_token or token
        self.fitness_token = fitness_token or token
        self._client = AsyncClient(
            base_url=root_url["tc"],
            timeout=60,
            transport=transport,
        )

    @classmethod
    async def create(
        cls,
        cas_client: CASClient,
        subsystem: Subsystem | str | None = None,
    ) -> "TCClient":
        """使用已登录的 CASClient 通过 OAuth 链换取 SPE-TOKEN JWT.

        Args:
            cas_client: 已完成登录的 CASClient(已持有 SOURCEID_TGC cookie)
            subsystem: 指定只换取某个子系统的 token; 为 None 时同时换取两个子系统

        Returns:
            已配置好 SPE-TOKEN 的 TCClient(使用完毕请调用 aclose 或使用 async with)
        """
        from pyustc.tc.core.auth import login_with_cas

        client = cls()
        if subsystem is None or Subsystem(subsystem) is Subsystem.SUNSHINE:
            sc = await login_with_cas(cas_client, Subsystem.SUNSHINE)
            client.sunshine_token = sc.sunshine_token
            await sc.aclose()
        if subsystem is None or Subsystem(subsystem) is Subsystem.FITNESS:
            fc = await login_with_cas(cas_client, Subsystem.FITNESS)
            client.fitness_token = fc.fitness_token
            await fc.aclose()
        # 若 CASClient 上带有 tc 平台会话 cookie(SPE-CASTGC), 同步到当前客户端
        cas_http = cast(AsyncClient | None, getattr(cas_client, "_client", None))
        if cas_http is not None:
            for cookie in cas_http.cookies.jar:
                if cookie.name == "SPE-CASTGC" and cookie.value:
                    client.set_cookie(
                        "SPE-CASTGC",
                        cookie.value,
                        domain=cookie.domain or "tc.ustc.edu.cn",
                    )
        return client

    def token_for(self, subsystem: Subsystem | str) -> str:
        """获取指定子系统的 SPE-TOKEN JWT."""
        sub = Subsystem(subsystem)
        token = self.sunshine_token if sub is Subsystem.SUNSHINE else self.fitness_token
        if not token:
            raise ValueError(f"当前 TCClient 未配置 {sub.value} 子系统的 token")
        return token

    @property
    def token(self) -> str:
        """返回当前主 token(优先 sunshine)."""
        return self.sunshine_token or self.fitness_token

    @token.setter
    def token(self, value: str) -> None:
        self.sunshine_token = value
        self.fitness_token = value

    async def __aenter__(self) -> Self:
        await self._client.__aenter__()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None = None,
        exc_value: BaseException | None = None,
        traceback: TracebackType | None = None,
    ) -> None:
        await self._client.__aexit__(exc_type, exc_value, traceback)

    async def aclose(self) -> None:
        """关闭底层 HTTP 连接."""
        await self._client.aclose()

    def set_cookie(self, name: str, value: str, domain: str = "tc.ustc.edu.cn") -> None:
        """向客户端 cookie jar 写入 cookie(用于保存 SPE-CASTGC 等平台会话 cookie)."""
        self._client.cookies.set(name, value, domain=domain)

    def _subsystem_for_path(self, path: str) -> Subsystem | None:
        clean = path.lstrip("/")
        if clean.startswith("sunshine/"):
            return Subsystem.SUNSHINE
        if clean.startswith("fitness/"):
            return Subsystem.FITNESS
        return None

    def _auth_headers(self, path: str, json_body: bool = True) -> dict[str, str]:
        headers: dict[str, str] = {}
        sub = self._subsystem_for_path(path)
        token = ""
        if sub is Subsystem.SUNSHINE:
            token = self.sunshine_token
            if not token:
                raise ValueError(
                    "当前 TCClient 缺少 sunshine 子系统的 SPE-TOKEN, 请先登录 sunshine 子系统"
                )
        elif sub is Subsystem.FITNESS:
            token = self.fitness_token
            if not token:
                raise ValueError(
                    "当前 TCClient 缺少 fitness 子系统的 SPE-TOKEN, 请先登录 fitness 子系统"
                )
        else:
            # /he/* 两个子系统的 JWT 均可使用
            token = self.fitness_token or self.sunshine_token
        if token:
            headers["SPE-TOKEN"] = token
        if json_body:
            headers["Content-Type"] = "application/json;charset=UTF-8"
        return headers

    @staticmethod
    def _parse_json(resp: Response) -> dict[str, Any]:
        try:
            data = resp.json()
        except ValueError:
            return {
                "code": resp.status_code,
                "message": resp.text[:200],
                "_raw": resp.text,
            }
        if isinstance(data, dict):
            return cast(dict[str, Any], data)
        return {"code": resp.status_code, "data": data}

    async def post(
        self,
        path: str,
        data: dict[str, Any] | None = None,
        *,
        files: dict[str, Any] | list[tuple[str, Any]] | None = None,
        form: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """发送 JSON POST 请求(或 multipart 表单上传).

        Args:
            path: 以 ``/`` 开头的接口路径, 如 ``/sunshine/h5/studentHome/getStudentInfo``
            data: JSON 请求体(默认 ``{}``)
            files: 传入则使用 multipart/form-data 上传(此时不会强制 JSON Content-Type)
            form: multipart 请求中除文件外的普通表单字段

        Returns:
            解析后的响应字典 ``{code, message, data}``
        """
        if files is not None:
            headers = self._auth_headers(path, json_body=False)
            resp = await self._client.post(
                path, data=form, files=files, headers=headers
            )
        else:
            headers = self._auth_headers(path, json_body=True)
            resp = await self._client.post(
                path, json=data if data is not None else {}, headers=headers
            )
        return self._parse_json(resp)

    async def get(
        self, path: str, params: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """发送 GET 请求并解析 JSON 信封(仅少数接口支持 GET)."""
        resp = await self._client.get(
            path, params=params or {}, headers=self._auth_headers(path, json_body=False)
        )
        return self._parse_json(resp)

    async def get_bytes(self, path: str, params: dict[str, Any] | None = None) -> bytes:
        """发送 GET 请求并返回原始二进制内容(模板 PDF、图片等)."""
        resp = await self._client.get(
            path, params=params or {}, headers=self._auth_headers(path, json_body=False)
        )
        resp.raise_for_status()
        return resp.content

    async def post_bytes(self, path: str, data: dict[str, Any] | None = None) -> bytes:
        """发送 JSON POST 请求并返回原始二进制内容(如免跑模板预览 PNG)."""
        resp = await self._client.post(
            path,
            json=data if data is not None else {},
            headers=self._auth_headers(path, json_body=True),
        )
        resp.raise_for_status()
        return resp.content
