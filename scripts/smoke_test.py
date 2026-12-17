"""最小验证脚本（不需要 API Key）。

运行：
    python scripts/smoke_test.py

依次验证：知识库加载、BM25 检索、经济补偿测算、加班费测算。
用于 README 的「4.5 验证是否跑通」与现场演示前的快速自检。
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from knowledge_base import get_documents, get_retriever, overview  # noqa: E402
from tools import build_default_registry  # noqa: E402


def main() -> int:
    data = overview()
    print("=" * 60)
    print(f"知识库：{data['total_articles']} 条条文，"
          f"{len(data['laws'])} 部法规")
    for item in data["laws"]:
        print(f"  - {item['law']}：{item['count']} 条")
    print(f"文档对象：{len(get_documents())} 个")

    print("=" * 60)
    query = "公司没签劳动合同，可以主张二倍工资吗？"
    results = get_retriever().search(query, top_k=3)
    print(f"检索示例：{query}")
    for item in results:
        print(f"  [{item['score']}] {item['source']} {item['title']}")
    assert results, "检索结果为空，知识库或检索器异常"

    registry = build_default_registry()
    print("=" * 60)
    severance = json.loads(registry.call("calculate_severance", {
        "monthly_salary": 10000,
        "years": 2.5,
        "termination_type": "illegal_dismissal",
    }))
    print("补偿测算示例：月薪 10000，工作 2.5 年，违法解除")
    print(f"  公式：{severance['formula']}")
    print(f"  金额：{severance['amount']} 元")
    assert severance.get("amount", 0) > 0

    overtime = json.loads(registry.call("calculate_overtime_pay", {
        "monthly_salary": 21750,
        "weekday_hours": 8,
        "holiday_hours": 3,
    }))
    print("加班费测算示例：月薪 21750，工作日 8 小时 + 法定节假日 3 小时")
    print(f"  公式：{overtime['formula']}")
    print(f"  合计：{overtime['total']} 元")
    assert overtime.get("total", 0) > 0

    print("=" * 60)
    print("最小验证通过。下一步：配置 .env 后运行 streamlit run app.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
