"""阳光跑场地与跑步开关接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def get_venue_status(client: TCClient) -> dict[str, Any]:
    """查询阳光跑各场地的运行状态与点位概况.

    Returns:
        响应信封, ``data`` 为场地列表. 每项包含 ``venueId``、``venueName``、
        ``inRunningPeriod`` (当前是否在可跑步时段内)、``configCompleteFlag``、
        ``startTime`` / ``endTime`` (每日可跑时段)、``locationList`` (点位编号列表等).
        前端跑步页会选取第一个 ``inRunningPeriod`` 且 ``configCompleteFlag`` 为真的场地作为默认跑步场地.
    """
    return await client.post(
        "/sunshine/h5/studentTask/studentRunning/getVenueStatus", {}
    )


async def current_running_task(client: TCClient) -> dict[str, Any]:
    """查询当前正在进行中的跑步实例(无进行中的跑步时 data 为空)."""
    return await client.post(
        "/sunshine/h5/studentTask/studentRunning/currentRunningTask", {}
    )


async def pre_check_running(client: TCClient, task_id: int) -> dict[str, Any]:
    """跑步前预检(当日次数是否用完、当周次数是否用完、是否受上课时间限制)."""
    return await client.post(
        "/sunshine/h5/studentTask/studentRunning/preCheckRunning", {"taskId": task_id}
    )


async def switch_status(
    client: TCClient,
    task_id: int,
    class_id: int | str,
    venue_id: int | str,
    status: int,
) -> dict[str, Any]:
    """开始或结束跑步(写操作).

    Args:
        task_id: 阳光跑学期任务 ID
        class_id: 任务班级 ID(来自 ``list_student_task`` 的 ``peClassId``)
        venue_id: 跑步场地 ID(snowflake 字符串, 来自场地列表)
        status: 0=开始跑步(START), 1=结束跑步(FINISH)

    Returns:
        响应信封(成功时 ``data`` 为 ``True``).无相机核验数据结束时不会产生有效成绩记录.
    """
    return await client.post(
        "/sunshine/h5/studentTask/studentRunning/switchStatus",
        {
            "taskId": task_id,
            "classId": class_id,
            "venueId": venue_id,
            "status": status,
        },
    )
