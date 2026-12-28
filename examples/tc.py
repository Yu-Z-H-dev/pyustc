"""示例: 体育教学平台(tc.ustc.edu.cn)子包用法. 仅使用只读接口.

运行方式:
    python examples/tc.py
"""

import asyncio
from getpass import getpass

from pyustc import CASClient
from pyustc.tc import TCClient
from pyustc.tc.fitness import result as fitness_result
from pyustc.tc.fitness import task as fitness_task
from pyustc.tc.he import system as he_system
from pyustc.tc.sunshine import home as sunshine_home
from pyustc.tc.sunshine import task as sunshine_task


async def main() -> None:
    username = await asyncio.to_thread(input, "学号: ")
    password = await asyncio.to_thread(getpass, "CAS 密码: ")

    async with (
        CASClient.login_by_pwd(username, password) as cas,
        await TCClient.create(cas) as client,
    ):
        info = await sunshine_home.get_student_info(client)
        print("阳光跑学生信息 code:", info.get("code"))

        tasks = await sunshine_task.list_student_task(client)
        print("阳光跑任务数:", len(tasks.get("data") or []))

        fitness = await fitness_result.get_recent_fitness_result(client)
        data = fitness.get("data") or {}
        print("最近体测总分:", data.get("totalScore"), "等级:", data.get("level"))

        current = await fitness_task.get_current_fitness_task(client)
        print("当前体测任务:", (current.get("data") or {}).get("fitnessName"))

        school = await he_system.get_school_info(client)
        print("学校信息 code:", school.get("code"))


if __name__ == "__main__":
    asyncio.run(main())
