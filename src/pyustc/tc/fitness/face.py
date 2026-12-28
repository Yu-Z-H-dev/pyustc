"""体质测试人脸注册与头像资料接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def get_face_register_info(client: TCClient, face_id: str) -> dict[str, Any]:
    """查询体测人脸注册审核记录详情(POST 接口, GET 会报内部异常).

    Args:
        face_id: 人脸注册申请 ID(取自 ``get_notify`` 返回的 ``faceRegisterList`` 中元素的 ``id``)
    """
    return await client.post(
        "/fitness/faceRegister/getFaceRegisterInfo", {"id": face_id}
    )


async def apply_face_register(
    client: TCClient,
    campus_card_attachment: dict[str, str],
    photo_attachment: dict[str, str],
    reason: str = "",
) -> dict[str, Any]:
    """提交体测重新人脸注册审核申请(写操作).

    Args:
        campus_card_attachment: 校园卡照片附件, 形如 ``{"fileName": "...", "fileUrl": "/fitfile/..."}``
        photo_attachment: 新的人脸照片附件, 形如 ``{"fileName": "...", "fileUrl": "/fitfile/..."}``
        reason: 申请理由(提交字段名为 ``exemptionReason``)
    """
    return await client.post(
        "/fitness/fitnessH5/applyFaceRegister",
        {
            "campusCardAttachment": campus_card_attachment,
            "photoAttachment": photo_attachment,
            "exemptionReason": reason,
        },
    )


async def update_avatar_index(
    client: TCClient, avatar_index: int | str
) -> dict[str, Any]:
    """更新体测预设头像索引(写操作, 字段名为 ``avatarIndex``)."""
    return await client.post(
        "/fitness/fitnessH5/updateAvatarIndex", {"avatarIndex": avatar_index}
    )


async def update_photo(client: TCClient, image_data: str) -> dict[str, Any]:
    """更新体测人脸照片(写操作).

    Args:
        image_data: 图片的 Base64 字符串(不要带 ``data:image/...;base64,`` 前缀)
    """
    return await client.post(
        "/fitness/fitnessH5/updatePhoto", {"imageData": image_data}
    )
