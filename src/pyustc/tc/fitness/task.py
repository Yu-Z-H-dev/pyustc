"""体质测试任务与公告接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def get_current_fitness_task(client: TCClient) -> dict[str, Any]:
    """获取当前体测任务(fitnessId、任务名称、起止日期、体测状态、是否开放免测等)."""
    return await client.post("/fitness/fitnessH5/getCurrentFitnessTask", {})


async def list_student_fitness_task(client: TCClient) -> dict[str, Any]:
    """列出学生历年的体测任务列表."""
    return await client.post("/fitness/fitnessH5/listStudentFitnessTask", {})


async def get_current_notice(client: TCClient) -> dict[str, Any]:
    """获取当前体测公告(无公告时 ``data`` 为 None)."""
    return await client.post("/fitness/fitnessH5/getCurrentNotice", {})


async def get_notify(client: TCClient) -> dict[str, Any]:
    """获取体测首页红点通知(人脸注册审核、免测 ID、是否全局关闭免测等)."""
    return await client.post("/fitness/fitnessH5/getNotify", {})
