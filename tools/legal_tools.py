"""业务工具：法规检索、经济补偿测算、加班费测算、知识库范围查询。

工具函数统一接收 ``args: dict``，返回可 JSON 序列化的 dict。所有数值
计算都只做「按用户输入套法定公式」，不做个案法律判断，结果中保留
法律依据与适用前提，避免智能体把测算结果说成确定的法律结论。
"""

from __future__ import annotations

import json
from typing import Any, Dict, List

from knowledge_base import DEFAULT_TOP_K, get_retriever, overview

from .registry import ToolError

STATUTORY_MONTHLY_WORK_DAYS = 21.75
STATUTORY_DAILY_HOURS = 8.0

TERMINATION_TYPES = {
    "economic_compensation": "经济补偿（N）",
    "n_plus_1": "经济补偿加代通知金（N+1）",
    "illegal_dismissal": "违法解除赔偿金（2N）",
    "negotiated": "协商一致解除的经济补偿（N）",
}


def _as_float(args: Dict[str, Any], key: str, *, required: bool = True,
              minimum: float = 0.0) -> float:
    value = args.get(key)
    if value is None or value == "":
        if required:
            raise ToolError(f"缺少参数 {key}")
        return 0.0
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ToolError(f"参数 {key} 必须是数字，收到：{value!r}") from exc
    if number < minimum:
        raise ToolError(f"参数 {key} 不能小于 {minimum}，收到：{number}")
    return number


def _compensation_months(years: float) -> float:
    """按《劳动合同法》第四十七条折算补偿月数。

    每满一年计一个月；六个月以上不满一年按一年计；不满六个月计半个月。
    """
    if years <= 0:
        raise ToolError("工作年限必须大于 0")
    whole = int(years)
    fraction = round(years - whole, 4)
    if whole == 0:
        return 1.0 if fraction >= 0.5 else 0.5
    if fraction == 0:
        return float(whole)
    return float(whole) + (1.0 if fraction >= 0.5 else 0.5)


def _monthly_wage_base(monthly_salary: float,
                       local_avg_salary: float) -> tuple[float, bool]:
    """应用「三倍社平工资封顶」规则，返回（计发基数, 是否封顶）。"""
    if local_avg_salary <= 0:
        return monthly_salary, False
    cap = round(local_avg_salary * 3, 2)
    if monthly_salary > cap:
        return cap, True
    return monthly_salary, False


def search_labor_law(args: Dict[str, Any]) -> Dict[str, Any]:
    """检索劳动法知识库。回答法律条文、权利义务、解除、工资、工时、社保、
    年休假、竞业限制等问题前，必须先调用本工具。参数：query（检索问题），
    top_k（可选，返回条数，默认 4）。
    """
    query = str(args.get("query", "")).strip()
    if not query:
        raise ToolError("query 不能为空")
    top_k = int(args.get("top_k") or DEFAULT_TOP_K)
    results = get_retriever().search(query, top_k=top_k)
    response: Dict[str, Any] = {
        "query": query,
        "total": len(results),
        "results": results,
    }
    if not results:
        response["message"] = (
            "本地知识库未检索到相关条文。请明确告知用户当前知识库不足以回答，"
            "不要凭记忆补充法律条文或条文号。"
        )
    return response


def calculate_severance(args: Dict[str, Any]) -> Dict[str, Any]:
    """测算解除/终止劳动合同的经济补偿（N）、代通知金（N+1）或违法解除
    赔偿金（2N）。参数：monthly_salary（解除前十二个月平均工资，元），
    years（在本单位工作年限，可为小数），termination_type（
    economic_compensation / n_plus_1 / illegal_dismissal / negotiated），
    local_avg_salary（可选，当地上年度职工月平均工资，用于三倍封顶）。
    """
    monthly_salary = _as_float(args, "monthly_salary", minimum=0.01)
    years = _as_float(args, "years", minimum=0.01)
    local_avg_salary = _as_float(args, "local_avg_salary", required=False)
    termination_type = str(
        args.get("termination_type") or "economic_compensation"
    ).strip()

    if termination_type not in TERMINATION_TYPES:
        raise ToolError(
            "termination_type 必须是以下之一："
            + "、".join(TERMINATION_TYPES)
        )

    months = _compensation_months(years)
    base_salary, capped = _monthly_wage_base(monthly_salary, local_avg_salary)
    if capped:
        months = min(months, 12.0)

    compensation = round(base_salary * months, 2)
    if termination_type == "illegal_dismissal":
        amount = round(compensation * 2, 2)
        formula = f"2 × {base_salary:.2f} × {months:g} = {amount:.2f}"
        legal_basis = ["《中华人民共和国劳动合同法》第八十七条",
                       "《中华人民共和国劳动合同法》第四十七条"]
    elif termination_type == "n_plus_1":
        amount = round(compensation + monthly_salary, 2)
        formula = (
            f"{base_salary:.2f} × {months:g} + 代通知金 {monthly_salary:.2f}"
            f" = {amount:.2f}"
        )
        legal_basis = ["《中华人民共和国劳动合同法》第四十条",
                       "《中华人民共和国劳动合同法》第四十七条"]
    else:
        amount = compensation
        formula = f"{base_salary:.2f} × {months:g} = {amount:.2f}"
        legal_basis = ["《中华人民共和国劳动合同法》第四十七条"]
        if termination_type == "negotiated":
            legal_basis.insert(0, "《中华人民共和国劳动合同法》第三十六条")
            legal_basis.insert(1, "《中华人民共和国劳动合同法》第四十六条")

    notes: List[str] = [
        "月工资指劳动合同解除或终止前十二个月的平均工资。",
        "补偿月数按每满一年一个月计算；六个月以上不满一年按一年，"
        "不满六个月按半个月。",
    ]
    if capped:
        notes.append(
            "月工资高于当地上年度职工月平均工资三倍，已按三倍封顶，"
            "且补偿年限最高不超过十二年。"
        )
    if termination_type == "n_plus_1":
        notes.append(
            "N+1 中的「+1」是代通知金，仅在用人单位依据第四十条解除且"
            "未提前三十日书面通知时适用，不是所有解除情形都适用。"
        )
    if termination_type == "illegal_dismissal":
        notes.append(
            "2N 适用于用人单位违法解除或终止劳动合同；与 N、N+1 是"
            "互斥的适用路径，不能重复主张。"
        )
    if termination_type == "economic_compensation":
        notes.append(
            "并非所有解除都有经济补偿，需先确认是否属于第四十六条列举情形。"
        )

    return {
        "termination_type": termination_type,
        "termination_label": TERMINATION_TYPES[termination_type],
        "monthly_salary": round(monthly_salary, 2),
        "years": years,
        "compensation_months": months,
        "base_salary": round(base_salary, 2),
        "cap_applied": capped,
        "amount": amount,
        "formula": formula,
        "legal_basis": legal_basis,
        "notes": notes,
    }


def calculate_overtime_pay(args: Dict[str, Any]) -> Dict[str, Any]:
    """测算加班工资。参数：monthly_salary（正常工作时间月工资，元），
    weekday_hours（工作日延长工时），rest_day_hours（休息日加班工时），
    holiday_hours（法定休假日加班工时）。按 21.75 天/月、8 小时/天折算。
    """
    monthly_salary = _as_float(args, "monthly_salary", minimum=0.01)
    weekday_hours = _as_float(args, "weekday_hours", required=False)
    rest_day_hours = _as_float(args, "rest_day_hours", required=False)
    holiday_hours = _as_float(args, "holiday_hours", required=False)
    if weekday_hours + rest_day_hours + holiday_hours <= 0:
        raise ToolError("至少需要提供一类大于 0 的加班工时")

    hourly_wage = monthly_salary / STATUTORY_MONTHLY_WORK_DAYS / STATUTORY_DAILY_HOURS
    weekday_pay = round(hourly_wage * 1.5 * weekday_hours, 2)
    rest_day_pay = round(hourly_wage * 2.0 * rest_day_hours, 2)
    holiday_pay = round(hourly_wage * 3.0 * holiday_hours, 2)
    total = round(weekday_pay + rest_day_pay + holiday_pay, 2)

    return {
        "monthly_salary": round(monthly_salary, 2),
        "hourly_wage": round(hourly_wage, 2),
        "weekday_hours": weekday_hours,
        "rest_day_hours": rest_day_hours,
        "holiday_hours": holiday_hours,
        "breakdown": {
            "工作日延长工时（1.5 倍）": weekday_pay,
            "休息日加班（2 倍，未安排补休）": rest_day_pay,
            "法定休假日加班（3 倍）": holiday_pay,
        },
        "total": total,
        "formula": (
            f"时薪 = {monthly_salary:.2f} ÷ 21.75 ÷ 8 = {hourly_wage:.2f} 元；"
            f"合计 = 1.5×{weekday_hours:g}h + 2×{rest_day_hours:g}h + "
            f"3×{holiday_hours:g}h = {total:.2f} 元"
        ),
        "legal_basis": ["《中华人民共和国劳动法》第四十四条"],
        "notes": [
            "折算标准为月计薪天数 21.75 天、每日 8 小时。",
            "休息日加班可以优先安排补休；法定休假日加班不能以补休替代。",
            "此处仅按用户提供的月工资与工时测算，未考虑地方性规定、"
            "最低工资、加班审批与考勤证据等个案因素。",
        ],
    }


def list_law_topics(args: Dict[str, Any]) -> Dict[str, Any]:
    """列出本地知识库覆盖的法律与条文范围。当用户询问「你能回答哪些问题」
    「知识库包含什么」时调用。无参数。
    """
    data = overview()
    return {
        "total_articles": data["total_articles"],
        "laws": [
            {
                "law": item["law"],
                "count": item["count"],
                "titles": [article["title"] for article in item["articles"]],
            }
            for item in data["laws"]
        ],
        "note": "知识库仅覆盖上述条文；超出范围的问题必须明确说明未收录。",
    }


def search_tool_result_to_json(result: str) -> Dict[str, Any]:
    """把工具返回的 JSON 字符串解析回 dict，供前端展示引用来源。"""
    try:
        data = json.loads(result)
    except (TypeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}
