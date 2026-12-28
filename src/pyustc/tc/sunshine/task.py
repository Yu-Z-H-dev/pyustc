"""阳光跑任务与跑步记录查询接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def list_student_task(client: TCClient) -> dict[str, Any]:
    """列出学生所属的阳光跑学期任务(含跑步规则 config 与班级 peClassId)."""
    return await client.post("/sunshine/h5/studentTask/listStudentTask", {})


async def get_student_task(client: TCClient, task_id: int) -> dict[str, Any]:
    """查询指定阳光跑任务的详情与规则配置."""
    return await client.post(
        "/sunshine/h5/studentTask/getStudentTask", {"taskId": task_id}
    )


async def get_student_task_overview(client: TCClient, task_id: int) -> dict[str, Any]:
    """查询指定任务的学期总览(总里程、次数、免跑状态等)."""
    return await client.post(
        "/sunshine/h5/studentTask/getStudentTaskOverview", {"taskId": task_id}
    )


async def get_student_task_day_overview(
    client: TCClient, task_id: int, date: str
) -> dict[str, Any]:
    """查询指定任务在某一日的跑步总览.

    Args:
        task_id: 阳光跑学期任务 ID
        date: 日期, 格式 ``YYYY-MM-DD``
    """
    return await client.post(
        "/sunshine/h5/studentTask/getStudentTaskDayOverview",
        {"taskId": task_id, "date": date},
    )


async def list_student_task_completion(
    client: TCClient, task_id: int
) -> dict[str, Any]:
    """查询指定任务的完成记录列表."""
    return await client.post(
        "/sunshine/h5/studentTask/listStudentTaskCompletion", {"taskId": task_id}
    )


async def list_student_day_task_completion(
    client: TCClient, task_id: int, date: str
) -> dict[str, Any]:
    """查询指定任务在指定日期的完成记录列表."""
    return await client.post(
        "/sunshine/h5/studentTask/listStudentDayTaskCompletion",
        {"taskId": task_id, "date": date},
    )


async def list_student_segment_record(
    client: TCClient, running_task_id: int
) -> dict[str, Any]:
    """查询一次跑步实例的分段记录列表(仅相机核验跑产生分段数据).

    Args:
        running_task_id: 学生跑步任务实例 ID(非学期 taskId)
    """
    return await client.post(
        "/sunshine/h5/studentTask/listStudentSegmentRecord",
        {"runningTaskId": running_task_id},
    )


async def running_result(client: TCClient, running_task_id: int) -> dict[str, Any]:
    """查询一次跑步实例的成绩汇总(总里程、时长、是否违规)."""
    return await client.post(
        "/sunshine/h5/studentTask/runningResult",
        {"runningTaskId": running_task_id},
    )


async def get_abnormal_details(
    client: TCClient, running_task_id: int, record_id: int
) -> dict[str, Any]:
    """查询某次跑步中某条分段记录的异常详情.

    Args:
        running_task_id: 学生跑步任务实例 ID
        record_id: 分段记录 ID(字段名为 ``recordId``)
    """
    return await client.post(
        "/sunshine/h5/studentTask/getAbnormalDetails",
        {"runningTaskId": running_task_id, "recordId": record_id},
    )


async def mark_violation_read(client: TCClient, running_task_id: int) -> dict[str, Any]:
    """将指定跑步实例的违规通知标记为已读."""
    return await client.post(
        "/sunshine/h5/cheat/markViolationRead", {"runningTaskId": running_task_id}
    )
