"""体质测试评分规则、系统配置与运动报告接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def list_scoring_rule_type(client: TCClient) -> dict[str, Any]:
    """列出体测评分规则类型(体测总分、平均分等)."""
    return await client.post("/fitness/scoringRule/listScoringRuleType", {})


async def get_sys_log_message(client: TCClient) -> dict[str, Any]:
    """获取体测系统配置信息(logo、版权、主题色、报告/消息开关等)."""
    return await client.post("/fitness/sys/getSysLogMessage", {})


async def report_detail(client: TCClient, report_id: str) -> dict[str, Any]:
    """查询运动报告详情.

    Note:
        需要服务端开启运动报告功能; 未开启时返回 code=990009"运动报告未开启".
    """
    return await client.post("/fitness/h5/report/detail", {"reportId": report_id})


async def report_unread_count(client: TCClient) -> dict[str, Any]:
    """查询运动报告未读数(返回 ``{count, enabled}``)."""
    return await client.post("/fitness/h5/report/unreadCount", {})


async def report_page(
    client: TCClient,
    page_no: int = 1,
    page_size: int = 10,
    project_id: int | str | None = None,
) -> dict[str, Any]:
    """分页查询运动报告列表.

    Args:
        page_no: 页码(从 1 开始, 字段名为 ``pageNo``)
        page_size: 每页条数(字段名为 ``pageSize``)
        project_id: 可选按体测项目 ID 过滤

    Note:
        服务端未开启运动报告功能时返回 code=990009.
    """
    body: dict[str, Any] = {"pageNo": page_no, "pageSize": page_size}
    if project_id is not None:
        body["projectId"] = str(project_id)
    return await client.post("/fitness/h5/report/page", body)


async def report_latest_by_project(client: TCClient) -> dict[str, Any]:
    """查询各项目最新一次运动报告(服务端未开启报告功能时返回 code=990009)."""
    return await client.post("/fitness/h5/report/latestByProject", {})
