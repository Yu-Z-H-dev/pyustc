"""体质测试场地排期与预约接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def list_current_fitness_venue(
    client: TCClient, fitness_id: int | str
) -> dict[str, Any]:
    """列出指定体测任务下的场地列表(含项目与可约状态概要, 不含详细时段).

    Args:
        fitness_id: 体测任务 ID(snowflake 字符串)
    """
    return await client.post(
        "/fitness/fitnessH5/listCurrentFitnessVenue", {"fitnessId": str(fitness_id)}
    )


async def get_current_fitness_venue(
    client: TCClient, venue_id: int | str, fitness_id: int | str
) -> dict[str, Any]:
    """查询指定体测场地的可约日期与时段详情(``venueScheduleList``).

    Args:
        venue_id: 体测场地 ID(两个 ID 均为必填)
        fitness_id: 体测任务 ID
    """
    return await client.post(
        "/fitness/fitnessH5/getCurrentFitnessVenue",
        {"venueId": str(venue_id), "fitnessId": str(fitness_id)},
    )


async def list_student_fitness_reservation(
    client: TCClient, student_id: int | str
) -> dict[str, Any]:
    """查询学生的体测预约记录列表.

    Args:
        student_id: 学生内部 userId(来自 ``get_h5_login_user_info`` 的 ``userId``, 非学号)
    """
    return await client.post(
        "/fitness/fitnessH5/listStudentFitnessReservation",
        {"studentId": str(student_id)},
    )


async def reserve_fitness(
    client: TCClient,
    venue_id: int | str,
    fitness_id: int | str,
    fitness_date: str,
    fitness_start_time: str,
    fitness_end_time: str,
    student_id: int | str | None = None,
) -> dict[str, Any]:
    """预约体测场地时段(写操作).

    Args:
        venue_id: 体测场地 ID
        fitness_id: 体测任务 ID
        fitness_date: 预约日期(格式 ``YYYY-MM-DD``, 须在今天或以后)
        fitness_start_time: 预约时段开始时间(格式 ``HH:MM``, 字段名为 ``fitnessStartTime``)
        fitness_end_time: 预约时段结束时间(格式 ``HH:MM``, 字段名为 ``fitnessEndTime``)
        student_id: 可选学生内部 userId(建议传入, 取自 ``get_h5_login_user_info`` 的 ``userId``)
    """
    body: dict[str, Any] = {
        "venueId": str(venue_id),
        "fitnessId": str(fitness_id),
        "fitnessDate": fitness_date,
        "fitnessStartTime": fitness_start_time,
        "fitnessEndTime": fitness_end_time,
    }
    if student_id is not None:
        body["studentId"] = str(student_id)
    return await client.post("/fitness/fitnessH5/reserveFitness", body)


async def cancel_fitness_reservation(
    client: TCClient, reservation_id: int | str, student_id: int | str | None = None
) -> dict[str, Any]:
    """取消体测预约(写操作).

    Args:
        reservation_id: 预约记录 ID(``reservationId``)
        student_id: 学生内部 userId(服务端校验非空, 不传时报 990005"学生Id不能为空")
    """
    body: dict[str, Any] = {"reservationId": str(reservation_id)}
    if student_id is not None:
        body["studentId"] = str(student_id)
    return await client.post("/fitness/fitnessH5/cancelFitnessReservation", body)
