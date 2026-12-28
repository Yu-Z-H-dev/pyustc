"""统一认证平台公共枚举接口."""

from typing import Any

from pyustc.tc.core.client import TCClient


async def ethnicity_options(client: TCClient) -> dict[str, Any]:
    """获取民族下拉选项(value/label 列表)."""
    return await client.post("/he/enum/ethnicityOptions", {})


async def province_options(client: TCClient) -> dict[str, Any]:
    """获取省份下拉选项(行政区划代码与名称列表)."""
    return await client.post("/he/enum/provinceOptions", {})
