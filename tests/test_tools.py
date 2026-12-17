"""工具层测试：注册、参数校验、金额计算。"""

from __future__ import annotations

import json

from tools import build_default_registry


def _call(name: str, args: dict) -> dict:
    registry = build_default_registry()
    return json.loads(registry.call(name, args))


def test_registry_contains_business_tools():
    registry = build_default_registry()
    assert set(registry.names()) == {
        "search_labor_law",
        "calculate_severance",
        "calculate_overtime_pay",
        "list_law_topics",
    }


def test_unknown_tool_returns_error_not_crash():
    registry = build_default_registry()
    result = json.loads(registry.call("no_such_tool", {}))
    assert "error" in result


def test_search_tool_returns_results_and_sources():
    data = _call("search_labor_law", {"query": "经济补偿怎么算"})
    assert data["total"] >= 1
    assert data["results"][0]["source"].startswith("《")
    assert data["results"][0]["text"]


def test_search_tool_out_of_scope_returns_guidance():
    data = _call("search_labor_law", {"query": "今天天气怎么样"})
    assert data["total"] == 0
    assert "未检索到" in data["message"]


def test_search_tool_rejects_empty_query():
    data = _call("search_labor_law", {"query": ""})
    assert "error" in data


def test_severance_two_and_half_years():
    data = _call("calculate_severance", {
        "monthly_salary": 10000,
        "years": 2.5,
        "termination_type": "economic_compensation",
    })
    assert data["compensation_months"] == 3.0
    assert data["amount"] == 30000.0


def test_severance_rounds_fractional_years():
    # 2.4 年：2 年 + 不满六个月按半个月 -> 2.5 个月
    data = _call("calculate_severance", {
        "monthly_salary": 10000,
        "years": 2.4,
        "termination_type": "economic_compensation",
    })
    assert data["compensation_months"] == 2.5
    assert data["amount"] == 25000.0


def test_severance_less_than_six_months():
    data = _call("calculate_severance", {
        "monthly_salary": 8000,
        "years": 0.4,
        "termination_type": "economic_compensation",
    })
    assert data["compensation_months"] == 0.5
    assert data["amount"] == 4000.0


def test_severance_exactly_six_months_counts_as_one_year():
    data = _call("calculate_severance", {
        "monthly_salary": 8000,
        "years": 0.5,
        "termination_type": "economic_compensation",
    })
    assert data["compensation_months"] == 1.0
    assert data["amount"] == 8000.0


def test_severance_illegal_dismissal_is_double():
    data = _call("calculate_severance", {
        "monthly_salary": 10000,
        "years": 2.5,
        "termination_type": "illegal_dismissal",
    })
    assert data["amount"] == 60000.0
    assert any("第八十七条" in item for item in data["legal_basis"])


def test_severance_n_plus_one_adds_notice_pay():
    data = _call("calculate_severance", {
        "monthly_salary": 10000,
        "years": 2.5,
        "termination_type": "n_plus_1",
    })
    assert data["amount"] == 40000.0


def test_severance_three_times_average_cap_and_twelve_year_limit():
    # 月薪 30000 > 3 * 8000 = 24000，基数按 24000 封顶，年限最多 12 年
    data = _call("calculate_severance", {
        "monthly_salary": 30000,
        "years": 15,
        "termination_type": "economic_compensation",
        "local_avg_salary": 8000,
    })
    assert data["cap_applied"] is True
    assert data["base_salary"] == 24000.0
    assert data["compensation_months"] == 12.0
    assert data["amount"] == 288000.0


def test_severance_rejects_invalid_type():
    data = _call("calculate_severance", {
        "monthly_salary": 10000,
        "years": 2,
        "termination_type": "unknown",
    })
    assert "error" in data


def test_severance_rejects_missing_salary():
    data = _call("calculate_severance", {
        "years": 2,
        "termination_type": "economic_compensation",
    })
    assert "error" in data


def test_overtime_pay_breakdown():
    data = _call("calculate_overtime_pay", {
        "monthly_salary": 21750,
        "weekday_hours": 8,
        "rest_day_hours": 8,
        "holiday_hours": 3,
    })
    assert data["hourly_wage"] == 125.0
    assert data["breakdown"]["工作日延长工时（1.5 倍）"] == 1500.0
    assert data["breakdown"]["休息日加班（2 倍，未安排补休）"] == 2000.0
    assert data["breakdown"]["法定休假日加班（3 倍）"] == 1125.0
    assert data["total"] == 4625.0


def test_overtime_rejects_zero_hours():
    data = _call("calculate_overtime_pay", {"monthly_salary": 21750})
    assert "error" in data


def test_list_law_topics():
    data = _call("list_law_topics", {})
    assert data["total_articles"] >= 20
    assert data["laws"]
    assert any("劳动合同法" in item["law"] for item in data["laws"])


def test_call_log_records_tool_usage():
    registry = build_default_registry()
    registry.call("list_law_topics", {})
    assert registry.call_log
    assert registry.call_log[-1]["name"] == "list_law_topics"
    assert registry.call_log[-1]["ok"] is True
