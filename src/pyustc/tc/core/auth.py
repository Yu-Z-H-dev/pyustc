"""
认证模块
========

认证链(学生身份必须走 ``*H5``, ``*Web`` 有教师/管理员角色墙):

1. CAS SOURCEID_TGC → ``GET /he/login/getCasUrl?loginType=sunshineH5|fitnessH5``
2. 跟随 302 重定向链(CAS login → callbackAuthorize → authorize → loginRedirect)
3. ``/{sub}/login/proxyLoginRedirectH5?code=<32位hex>`` → 302 到 H5 页面(code 位于 fragment)
4. 立即 ``POST /{sub}/login/getTokenByCode``(body ``{"code": "..."}``)换取 SPE-TOKEN JWT
5. 后续请求携带请求头 ``SPE-TOKEN: <JWT>``(有效期约 10 小时)

注意: 32 位 hex 的 proxy code 单次有效且生命周期很短, 拿到后必须立即交换;
两个子系统各自签发独立的 JWT, 不可交叉使用.
"""

import re
from types import TracebackType
from typing import Self, cast
from urllib.parse import parse_qs, urljoin, urlparse

from httpx import AsyncBaseTransport, AsyncClient

from pyustc._url import root_url
from pyustc.cas import CASClient

from .client import Subsystem, TCClient
from .errors import TCAuthenticationError

_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
)
_MAX_HOPS = 12


class _ChainTracker:
    """跟随重定向链, 并记录每一跳 Set-Cookie 中的 SPE-CASTGC."""

    def __init__(self, transport: AsyncBaseTransport | None = None) -> None:
        self._client = AsyncClient(
            base_url=root_url["tc"],
            timeout=30,
            follow_redirects=False,
            headers={"User-Agent": _BROWSER_UA},
            transport=transport,
        )
        self.castgc_cookie: str = ""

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
        await self._client.aclose()

    async def run_oauth_chain(self, tgc: str, subsystem: Subsystem) -> str:
        self._client.cookies.set(
            "SOURCEID_TGC", tgc, domain="id.ustc.edu.cn", path="/cas/"
        )
        login_type = f"{subsystem.value}H5"
        resp = await self._client.get(
            "/he/login/getCasUrl", params={"loginType": login_type}
        )
        if not resp.is_redirect or not resp.headers.get("Location"):
            raise TCAuthenticationError(
                f"getCasUrl 未返回重定向: HTTP {resp.status_code}"
            )

        url = urljoin(root_url["tc"], resp.headers["Location"])
        for _ in range(_MAX_HOPS):
            self._remember_castgc()
            code = _extract_proxy_code(url)
            if code is not None:
                return code
            parsed_host = urlparse(url).hostname or ""
            if parsed_host not in {"id.ustc.edu.cn", "tc.ustc.edu.cn"}:
                raise TCAuthenticationError(f"OAuth 重定向到非预期域名: {parsed_host}")
            step = await self._client.get(url)
            self._remember_castgc()
            location = step.headers.get("Location")
            if not (step.is_redirect and location):
                break
            url = urljoin(url, location)
            code = _extract_proxy_code(url)
            if code is not None:
                # 消费 proxyLoginRedirectH5 使服务端会话完整建立
                if "/proxyLoginRedirectH5" in url:
                    final = await self._client.get(url)
                    loc2 = final.headers.get("Location")
                    if loc2:
                        url = urljoin(url, loc2)
                        self._remember_castgc()
                break

        code = _extract_proxy_code(url)
        if code is None:
            raise TCAuthenticationError(
                f"OAuth 链未产出有效登录 code(最后地址: {url[:120]})"
            )
        return code

    def _remember_castgc(self) -> None:
        val = self._client.cookies.get("SPE-CASTGC")
        if isinstance(val, str) and val:
            self.castgc_cookie = val

    async def exchange_code(self, code: str, subsystem: Subsystem) -> str:
        resp = await self._client.post(
            f"/{subsystem.value}/login/getTokenByCode",
            json={"code": code},
            headers={"Content-Type": "application/json;charset=UTF-8"},
        )
        try:
            body = resp.json()
        except ValueError as exc:
            raise TCAuthenticationError(
                f"getTokenByCode 返回非 JSON (HTTP {resp.status_code})"
            ) from exc
        if not isinstance(body, dict):
            raise TCAuthenticationError("getTokenByCode 响应格式异常")
        body_map = cast(dict[str, object], body)
        token = body_map.get("data")
        if body_map.get("code") != 200 or not isinstance(token, str) or not token:
            raise TCAuthenticationError(
                f"getTokenByCode 失败: code={body_map.get('code')}, message={body_map.get('message')}"
            )
        return token


def _extract_proxy_code(url: str) -> str | None:
    # proxyLoginRedirectH5?code=<32hex>(query)或 H5 fragment #/?code=<32hex>
    parsed = urlparse(url)
    for source in (parse_qs(parsed.query), parse_qs(parsed.fragment)):
        vals = source.get("code")
        if vals and re.fullmatch(r"[0-9a-fA-F]{32}", vals[0]):
            return vals[0]
    match = re.search(r"[?#&]code=([0-9a-fA-F]{32})(?:&|$)", url)
    return match.group(1) if match else None


def _get_tgc_from_cas_client(cas_client: CASClient) -> str:
    http_client = cast(AsyncClient | None, getattr(cas_client, "_client", None))
    if http_client is None:
        raise TCAuthenticationError(
            "传入的 cas_client 未初始化底层 HTTP 客户端(请先进入 async with)"
        )
    for domain in ("id.ustc.edu.cn", ".ustc.edu.cn"):
        tgc = http_client.cookies.get("SOURCEID_TGC", domain=domain)
        if isinstance(tgc, str) and tgc:
            return tgc
    tgc = http_client.cookies.get("SOURCEID_TGC")
    if isinstance(tgc, str) and tgc:
        return tgc
    raise TCAuthenticationError(
        "cas_client 中不存在 SOURCEID_TGC cookie, 请确认 CASClient 已登录"
    )


async def login_by_tgc(
    tgc: str,
    subsystem: Subsystem | str = Subsystem.SUNSHINE,
    *,
    transport: AsyncBaseTransport | None = None,
) -> TCClient:
    """使用 CAS 的 SOURCEID_TGC cookie 换取 SPE-TOKEN JWT 并构造 TCClient.

    Args:
        tgc: ``id.ustc.edu.cn`` 的 ``SOURCEID_TGC`` cookie 值
        subsystem: 要登录的子系统(``"sunshine"`` 或 ``"fitness"``)
        transport: 可选 httpx 传输层(用于测试)

    Returns:
        对应子系统已配置好 SPE-TOKEN 的 TCClient

    Raises:
        TCAuthenticationError: OAuth 链或 code 交换失败
    """
    sub = Subsystem(subsystem)
    async with _ChainTracker(transport=transport) as tracker:
        code = await tracker.run_oauth_chain(tgc, sub)
        token = await tracker.exchange_code(code, sub)
        castgc = tracker.castgc_cookie

    client = (
        TCClient(sunshine_token=token, transport=transport)
        if sub is Subsystem.SUNSHINE
        else TCClient(fitness_token=token, transport=transport)
    )
    if castgc:
        client.set_cookie("SPE-CASTGC", castgc, domain="tc.ustc.edu.cn")
    return client


async def login_with_cas(
    cas_client: CASClient,
    subsystem: Subsystem | str = Subsystem.SUNSHINE,
    *,
    transport: AsyncBaseTransport | None = None,
) -> TCClient:
    """使用已登录的 ``CASClient`` 登录 TC 指定子系统.

    Args:
        cas_client: 已进入 async with 且已完成登录的 CASClient
        subsystem: 子系统名(``"sunshine"``、``"fitness"``), 传 ``None`` 不支持;
            若需同时登录两个子系统请使用 ``await TCClient.create(cas_client)``
    """
    sub = Subsystem(subsystem)
    tgc = _get_tgc_from_cas_client(cas_client)
    client = await login_by_tgc(tgc, sub, transport=transport)

    cas_http = cast(AsyncClient | None, getattr(cas_client, "_client", None))
    if cas_http is not None:
        for cookie in cas_http.cookies.jar:
            if cookie.name == "SPE-CASTGC" and cookie.value:
                client.set_cookie(
                    "SPE-CASTGC", cookie.value, domain=cookie.domain or "tc.ustc.edu.cn"
                )
    return client


async def login_by_pwd(
    username: str | None = None,
    password: str | None = None,
    subsystem: Subsystem | str = Subsystem.SUNSHINE,
    *,
    transport: AsyncBaseTransport | None = None,
) -> TCClient:
    """通过 CAS 账号密码登录并换取 TC 子系统的 SPE-TOKEN JWT.

    Args:
        username: CAS 学号(缺省读环境变量 ``USTC_CAS_USR``)
        password: CAS 密码(缺省读环境变量 ``USTC_CAS_PWD``)
        subsystem: 目标子系统
        transport: 可选 httpx 传输层(用于测试)
    """
    async with CASClient.login_by_pwd(username, password) as cas:
        return await login_with_cas(cas, subsystem, transport=transport)


def login_with_token(
    token: str,
    subsystem: Subsystem | str | None = None,
    *,
    transport: AsyncBaseTransport | None = None,
) -> TCClient:
    """使用已有的 SPE-TOKEN JWT 直接构造客户端.

    Args:
        token: 已获取的 JWT 字符串
        subsystem: 若指定则只给该子系统设置 token; 为 None 时同时作为两个子系统的 token
            (仅在传入通用/单 token 测试场景下方便, 正式使用时建议分别指定子系统)
    """
    if subsystem is None:
        return TCClient(token, transport=transport)
    sub = Subsystem(subsystem)
    if sub is Subsystem.SUNSHINE:
        return TCClient(sunshine_token=token, transport=transport)
    return TCClient(fitness_token=token, transport=transport)
