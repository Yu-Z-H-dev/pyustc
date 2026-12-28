"""统一认证登录状态接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def get_current_login_status(client: TCClient) -> dict[str, Any]:
    """查询当前是否处于登录状态(``data`` 为 bool, 仅支持 GET)."""
    return await client.get("/he/login/getCurrentLoginStatus")
