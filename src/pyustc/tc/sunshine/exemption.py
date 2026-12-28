"""阳光跑免跑申请接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def list_exemption_type(client: TCClient) -> dict[str, Any]:
    """查询当前开放的免跑类型列表(如 code=1 弹性免跑)."""
    return await client.post("/sunshine/h5/studentExemption/listExemptionType", {})


async def get_student_task_list(client: TCClient) -> dict[str, Any]:
    """查询可申请免跑的任务班级列表(含是否需要确认单附件等配置)."""
    return await client.post("/sunshine/h5/studentExemption/getStudentTaskList", {})


async def list_exemption_apply(client: TCClient) -> dict[str, Any]:
    """查询本人全部免跑申请记录列表."""
    return await client.post("/sunshine/h5/studentExemption/listExemptionApply", {})


async def get_exemption_apply_info(
    client: TCClient, exemption_id: int
) -> dict[str, Any]:
    """查询某条免跑申请的详情.

    Args:
        exemption_id: 免跑申请 ID(字段名为 ``exemptionId``)
    """
    return await client.post(
        "/sunshine/h5/studentExemption/getExemptionApplyInfo",
        {"exemptionId": exemption_id},
    )


async def list_exemption_period(
    client: TCClient, task_class_list: list[dict[str, Any]]
) -> dict[str, Any]:
    """查询指定任务班级可申请免跑的周期选项(1..17 及 -1 全免).

    Args:
        task_class_list: 形如 ``[{"taskId": 21, "classId": 10495}]`` 的列表
    """
    return await client.post(
        "/sunshine/h5/studentExemption/listExemptionPeriod",
        {"taskClassList": task_class_list},
    )


async def exemption_apply(
    client: TCClient,
    apply_reason: str,
    attachment_list: list[dict[str, Any]],
    task_class_list: list[dict[str, Any]],
    exemption_type: int = 1,
    exemption_period_count: int = 1,
) -> dict[str, Any]:
    """提交免跑申请(写操作).

    Args:
        apply_reason: 申请理由
        attachment_list: 佐证材料列表, 形如 ``[{"fileUrl": "/sunfile/...", "fileName": "a.png"}]``;
            附件须先通过 ``pyustc.tc.sunshine.file.upload_file`` 上传
        task_class_list: 任务班级列表, 形如 ``[{"taskId": 21, "classId": 10495}]``
        exemption_type: 免跑类型, 0=全免(服务端当前关闭), 1=弹性免跑
        exemption_period_count: 免跑周期数(1..17, 或 -1 表示全免)
    """
    return await client.post(
        "/sunshine/h5/studentExemption/exemptionApply",
        {
            "applyReason": apply_reason,
            "attachmentList": attachment_list,
            "taskClassList": task_class_list,
            "exemptionType": exemption_type,
            "exemptionPeriodCount": exemption_period_count,
        },
    )


async def download_task_template(client: TCClient, task_id: int) -> bytes:
    """下载免跑确认单模板 PDF 二进制内容."""
    return await client.get_bytes(
        "/sunshine/h5/studentExemption/downloadTaskTemplate", {"taskId": task_id}
    )


async def preview_task_template(client: TCClient, task_id: int) -> bytes:
    """预览免跑确认单模板 PNG 二进制内容(POST 接口)."""
    return await client.post_bytes(
        "/sunshine/h5/studentExemption/previewTaskTemplate", {"taskId": task_id}
    )
