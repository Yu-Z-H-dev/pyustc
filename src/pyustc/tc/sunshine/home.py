"""阳光跑首页与个人数据接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def get_student_info(client: TCClient) -> dict[str, Any]:
    """获取当前学生档案(studentId、姓名、学号、学院、年级、班级、照片路径、人脸状态等)."""
    return await client.post("/sunshine/h5/studentHome/getStudentInfo", {})


async def get_today_record(client: TCClient) -> dict[str, Any]:
    """获取今日跑步计数/距离与全校日排名、总排名."""
    return await client.post("/sunshine/h5/studentHome/getTodayRecord", {})


async def get_running_record(client: TCClient, period: int = 3) -> dict[str, Any]:
    """获取周期跑步统计(概览、趋势、最佳记录与记录列表).

    Args:
        period: 统计周期, 0=日、1=周、2=月、3=学期
    """
    return await client.post(
        "/sunshine/h5/studentHome/getRunningRecord", {"period": period}
    )


async def get_notify(client: TCClient) -> dict[str, Any]:
    """获取首页红点通知汇总(申诉、免跑、人脸注册、违规 ID 列表)."""
    return await client.post("/sunshine/h5/studentHome/getNotify", {})


async def get_login_user_info(client: TCClient) -> dict[str, Any]:
    """获取当前登录用户信息(用户 ID、姓名、角色、头像地址等)."""
    return await client.post("/sunshine/user/getLoginUserInfo", {})
