"""工具层入口。

新增工具三步：
1. 在 ``legal_tools.py`` 写函数（第一个参数为 ``args: dict``）；
2. 在 ``build_default_registry`` 中注册并写明 schema；
3. 工具 description 要写清「什么时候调用」，模型靠它做决策。
"""

from __future__ import annotations

from .legal_tools import (
    calculate_overtime_pay,
    calculate_severance,
    list_law_topics,
    search_labor_law,
)
from .registry import Tool, ToolError, ToolRegistry


def build_default_registry() -> ToolRegistry:
    """构造项目默认工具注册表。"""
    registry = ToolRegistry()

    registry.register(
        search_labor_law,
        name="search_labor_law",
        description=(
            "检索本地劳动法知识库。凡是涉及法律条文、劳动合同解除或终止、"
            "经济补偿、工资工时、社保、年休假、竞业限制、仲裁时效等问题，"
            "必须先调用本工具取得条文依据，再作答。"
        ),
        parameters={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "检索问题，尽量保留用户原话中的关键事实与法律术语",
                },
                "top_k": {
                    "type": "integer",
                    "description": "返回条文数量，默认 4，范围 1-10",
                    "minimum": 1,
                    "maximum": 10,
                },
            },
            "required": ["query"],
        },
    )

    registry.register(
        calculate_severance,
        name="calculate_severance",
        description=(
            "测算解除或终止劳动合同的经济补偿（N）、代通知金（N+1）或"
            "违法解除赔偿金（2N）。当用户询问离职补偿、辞退赔偿、裁员赔偿"
            "金额时调用。必须先从用户处取得月工资与工作年限。"
        ),
        parameters={
            "type": "object",
            "properties": {
                "monthly_salary": {
                    "type": "number",
                    "description": "解除或终止前十二个月的平均工资（元）",
                },
                "years": {
                    "type": "number",
                    "description": "在本单位的工作年限，可为小数，如 2.5 表示两年半",
                },
                "termination_type": {
                    "type": "string",
                    "enum": [
                        "economic_compensation",
                        "n_plus_1",
                        "illegal_dismissal",
                        "negotiated",
                    ],
                    "description": (
                        "economic_compensation=经济补偿 N；n_plus_1=无过失性辞退"
                        "且未提前通知的 N+1；illegal_dismissal=违法解除 2N；"
                        "negotiated=协商一致解除的 N"
                    ),
                },
                "local_avg_salary": {
                    "type": "number",
                    "description": "可选。当地上年度职工月平均工资，用于三倍封顶判断",
                },
            },
            "required": ["monthly_salary", "years", "termination_type"],
        },
    )

    registry.register(
        calculate_overtime_pay,
        name="calculate_overtime_pay",
        description=(
            "测算工作日延长工时、休息日加班、法定休假日加班的加班工资。"
            "当用户询问加班费金额时调用。按 21.75 天/月、8 小时/天折算。"
        ),
        parameters={
            "type": "object",
            "properties": {
                "monthly_salary": {
                    "type": "number",
                    "description": "正常工作时间月工资（元）",
                },
                "weekday_hours": {
                    "type": "number",
                    "description": "工作日延长工作时间的小时数，默认 0",
                },
                "rest_day_hours": {
                    "type": "number",
                    "description": "休息日加班且未安排补休的小时数，默认 0",
                },
                "holiday_hours": {
                    "type": "number",
                    "description": "法定休假日加班的小时数，默认 0",
                },
            },
            "required": ["monthly_salary"],
        },
    )

    registry.register(
        list_law_topics,
        name="list_law_topics",
        description=(
            "列出本地知识库覆盖的法律与条文范围。当用户问「你能回答什么」"
            "「知识库有哪些内容」时调用。无参数。"
        ),
        parameters={"type": "object", "properties": {}},
    )

    return registry


__all__ = [
    "Tool",
    "ToolError",
    "ToolRegistry",
    "build_default_registry",
    "calculate_overtime_pay",
    "calculate_severance",
    "list_law_topics",
    "search_labor_law",
]
