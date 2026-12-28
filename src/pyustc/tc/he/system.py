"""统一认证平台系统配置接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def get_login_config(client: TCClient) -> dict[str, Any]:
    """获取登录页配置信息."""
    return await client.post("/he/system/getLoginConfig", {})


async def get_school_info(client: TCClient) -> dict[str, Any]:
    """获取学校信息(校名、版权、logo、主题色等)."""
    return await client.post("/he/system/getSchoolInfo", {})


async def get_themes(client: TCClient) -> dict[str, Any]:
    """获取可选主题配色列表."""
    return await client.post("/he/system/getThemes", {})
