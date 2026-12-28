"""体质测试成绩与汇总接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def get_recent_fitness_result(client: TCClient) -> dict[str, Any]:
    """获取最近一次体测成绩报告(总分、等级、各项目成绩与得分)."""
    return await client.post("/fitness/fitnessH5/getRecentFitnessResult", {})


async def get_historical_fitness_results(client: TCClient) -> dict[str, Any]:
    """获取历史体测成绩报告列表(按时间倒序)."""
    return await client.post("/fitness/fitnessH5/getHistoricalFitnessResults", {})


async def get_total_result(client: TCClient, grade_code: int | str) -> dict[str, Any]:
    """获取指定年级码对应的学年体测总分与推免评分汇总.

    Args:
        grade_code: 年级码(如 23 表示 2024-2025 学年; 也可从返回数据中的 gradeCode 获取)
    """
    return await client.post(
        "/fitness/fitnessH5/getTotalResult", {"gradeCode": grade_code}
    )


async def get_free_train_result_detail(client: TCClient) -> dict[str, Any]:
    """获取自由训练成绩详情列表(未开启或无数据时为空列表)."""
    return await client.post("/fitness/fitnessH5/getFreeTrainResultDetail", {})


async def get_student_fitness(
    client: TCClient, fitness_id: int | str, student_id: int | str | None = None
) -> dict[str, Any]:
    """查询指定体测任务下本人的参测状态与预约/免测信息.

    Args:
        fitness_id: 体测任务 ID(snowflake 字符串)
        student_id: 可选学生内部 ID(不传时服务端按当前登录人返回)
    """
    body: dict[str, Any] = {"fitnessId": str(fitness_id)}
    if student_id is not None:
        body["studentId"] = str(student_id)
    return await client.post("/fitness/fitnessH5/getStudentFitness", body)
