"""阳光跑人脸注册与头像资料接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def update_photo(client: TCClient, image_data: str) -> dict[str, Any]:
    """更新本人人脸照片(写操作).

    Args:
        image_data: 图片的 Base64 字符串(不要带 ``data:image/...;base64,`` 前缀)
    """
    return await client.post(
        "/sunshine/h5/studentHome/updatePhoto", {"imageData": image_data}
    )


async def update_avatar_index(
    client: TCClient, avatar_index: int | str
) -> dict[str, Any]:
    """更新预设头像索引(写操作, 字段名为 ``avatarIndex``)."""
    return await client.post(
        "/sunshine/h5/studentHome/updateAvatarIndex", {"avatarIndex": avatar_index}
    )


async def apply_face_register(
    client: TCClient,
    campus_card_attachment: dict[str, str],
    photo_attachment: dict[str, str],
    reason: str = "",
) -> dict[str, Any]:
    """提交重新注册人脸审核申请(写操作).

    Args:
        campus_card_attachment: 校园卡照片附件, 形如 ``{"fileName": "...", "fileUrl": "/sunfile/..."}``
        photo_attachment: 人脸照片附件, 形如 ``{"fileName": "...", "fileUrl": "/sunfile/..."}``
        reason: 申请说明(提交字段名为 ``exemptionReason``)
    """
    return await client.post(
        "/sunshine/h5/studentHome/applyFaceRegister",
        {
            "campusCardAttachment": campus_card_attachment,
            "photoAttachment": photo_attachment,
            "exemptionReason": reason,
        },
    )


async def get_face_register_info(client: TCClient, face_id: str) -> dict[str, Any]:
    """查询人脸注册审核记录详情.

    Args:
        face_id: 人脸注册申请 ID(取自 ``get_notify`` 返回的 ``faceRegisterList`` 中元素的 ``id``)
    """
    return await client.post(
        "/sunshine/faceRegister/getFaceRegisterInfo", {"id": face_id}
    )
