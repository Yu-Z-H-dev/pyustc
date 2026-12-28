"""体质测试登录用户信息接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def get_h5_login_user_info(client: TCClient) -> dict[str, Any]:
    """获取体测 H5 当前登录用户信息(userId、userName、loginName、性别、人脸状态等)."""
    return await client.post("/fitness/login/getH5LoginUserInfo", {})
