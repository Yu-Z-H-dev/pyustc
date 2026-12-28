"""体质测试文件上传接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def upload_file(
    client: TCClient,
    files: list[tuple[str, bytes]],
    student_id: int | str,
    fitness_id: int | str | None = None,
) -> dict[str, Any]:
    """上传体测附件(免测材料、校园卡/人脸照片等).

    Args:
        files: 文件列表, 每项为 ``(文件名, 文件字节内容)``, 表单字段名为 ``files``
        student_id: 学生内部 userId(取自 ``get_h5_login_user_info`` 的 ``userId``)
        fitness_id: 体测任务 ID(申请免测附件时建议一并传入, 会决定存储路径)

    Returns:
        完整响应信封; 成功时 ``data`` 为列表, 每项含 ``fileUrl`` 与 ``contextId``
    """
    form: dict[str, str] = {"studentId": str(student_id)}
    if fitness_id is not None:
        form["fitnessId"] = str(fitness_id)
    request_files = [
        ("files", (name, content, "application/octet-stream"))
        for name, content in files
    ]
    return await client.post("/fitness/file/upload", files=request_files, form=form)
