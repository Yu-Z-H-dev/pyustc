"""阳光跑文件上传接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def upload_file(
    client: TCClient,
    file: bytes,
    file_name: str,
    file_type: int = 9,
    content_type: str = "application/octet-stream",
) -> dict[str, Any]:
    """上传佐证材料或照片到阳光跑文件服务.

    Args:
        file: 文件二进制内容
        file_name: 原始文件名(含扩展名)
        file_type: 文件用途类型, 9=免跑/申诉佐证材料, 0=照片
        content_type: 文件的 MIME 类型(如 ``image/png``、``application/pdf``)

    Returns:
        完整响应信封; 成功时 ``data`` 形如 ``{"srcFileName": ..., "filePath": "/sunfile/..."}``
    """
    files = {"file": (file_name, file, content_type)}
    return await client.post(
        "/sunshine/file/uploadFile", files=files, form={"fileType": str(file_type)}
    )
