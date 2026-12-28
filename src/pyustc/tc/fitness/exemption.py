"""体质测试免测申请接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def list_student_fitness_exemption(
    client: TCClient, student_id: int | str
) -> dict[str, Any]:
    """查询学生的体测免测记录列表.

    Args:
        student_id: 学生内部 userId(字段名为 ``studentId``)
    """
    return await client.post(
        "/fitness/fitnessH5/listStudentFitnessExemption",
        {"studentId": str(student_id)},
    )


async def get_fitness_exemption_info(
    client: TCClient, exemption_id: int | str, student_id: int | str | None = None
) -> dict[str, Any]:
    """查询某条体测免测申请详情.

    Args:
        exemption_id: 免测申请 ID(字段名为 ``exemptionId``)
        student_id: 可选学生内部 userId
    """
    body: dict[str, Any] = {"exemptionId": exemption_id}
    if student_id is not None:
        body["studentId"] = str(student_id)
    return await client.post("/fitness/fitnessH5/getFitnessExemptionInfo", body)


async def apply_fitness_exemption(
    client: TCClient,
    fitness_id: int | str,
    exemption_reason: str,
    exemption_attachment_list: list[dict[str, Any]],
    student_id: int | str | None = None,
) -> dict[str, Any]:
    """提交体测免测申请(写操作).

    Args:
        fitness_id: 体测任务 ID(必填)
        exemption_reason: 免测理由(必填非空)
        exemption_attachment_list: 免测附件列表, 形如
            ``[{"contextId": ..., "fileName": "...", "fileUrl": "/fitfile/..."}]``;
            附件须先通过 ``pyustc.tc.fitness.file.upload_file`` 上传
        student_id: 学生内部 userId(建议传入)
    """
    body: dict[str, Any] = {
        "fitnessId": str(fitness_id),
        "exemptionReason": exemption_reason,
        "exemptionAttachmentList": exemption_attachment_list,
    }
    if student_id is not None:
        body["studentId"] = str(student_id)
    return await client.post("/fitness/fitnessH5/applyFitnessExemption", body)


async def cancel_fitness_exemption(
    client: TCClient,
    exemption_id: int | str,
    student_id: int | str,
    cancel_exemption_reason: str = "",
) -> dict[str, Any]:
    """撤销体测免测申请(写操作).

    Args:
        exemption_id: 免测记录 ID(``exemptionId``)
        student_id: 学生内部 userId
        cancel_exemption_reason: 撤销原因(已通过审核的免测记录撤销时非空必填)
    """
    return await client.post(
        "/fitness/fitnessH5/cancelFitnessExemption",
        {
            "exemptionId": exemption_id,
            "studentId": str(student_id),
            "cancelExemptionReason": cancel_exemption_reason,
        },
    )
