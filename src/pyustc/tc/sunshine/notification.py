"""阳光跑公告与通知接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def list_home_notification(client: TCClient) -> dict[str, Any]:
    """获取首页阳光跑通知/操作指南列表."""
    return await client.post("/sunshine/h5/notification/listHomeNotification", {})


async def list_all_notification(client: TCClient) -> dict[str, Any]:
    """获取全部阳光跑通知/操作指南列表."""
    return await client.post("/sunshine/h5/notification/listAllNotification", {})
