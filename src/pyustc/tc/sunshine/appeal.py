"""阳光跑里程申诉接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def list_appeal_record(client: TCClient) -> dict[str, Any]:
    """查询本人里程申诉记录列表."""
    return await client.post("/sunshine/h5/studentAppeal/listAppealRecord", {})


async def get_appeal_record_detail(client: TCClient, appeal_id: int) -> dict[str, Any]:
    """查询单条里程申诉详情.

    Args:
        appeal_id: 申诉记录 ID(字段名为 ``appealId``)
    """
    return await client.post(
        "/sunshine/h5/studentAppeal/getAppealRecordDetail", {"appealId": appeal_id}
    )


async def appeal_distance(
    client: TCClient,
    running_task_id: int,
    record_id_list: list[int],
    appeal_reason: str,
    appeal_attachment_list: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """对跑步记录提交里程申诉(写操作).

    Args:
        running_task_id: 跑步任务实例 ID
        record_id_list: 需要申诉的片段记录 ID 列表
        appeal_reason: 申诉理由(服务端优先校验此项非空)
        appeal_attachment_list: 申诉佐证附件列表, 形如 ``[{"fileName": "a.png", "fileUrl": "/sunfile/..."}]``
    """
    return await client.post(
        "/sunshine/h5/studentAppeal/appealDistance",
        {
            "runningTaskId": running_task_id,
            "recordIdList": record_id_list,
            "appealReason": appeal_reason,
            "appealAttachmentList": appeal_attachment_list or [],
        },
    )
