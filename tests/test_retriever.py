"""知识库与 BM25 检索测试。"""

from __future__ import annotations

from knowledge_base import get_documents, get_retriever, overview


def test_corpus_loads_at_least_twenty_articles():
    documents = get_documents()
    assert len(documents) >= 20
    assert all(doc.text for doc in documents)
    assert all(doc.source.startswith("《") for doc in documents)


def test_overview_groups_by_law():
    data = overview()
    assert data["total_articles"] == len(get_documents())
    assert data["laws"]
    for item in data["laws"]:
        assert item["count"] == len(item["articles"])


def test_search_probation_period():
    results = get_retriever().search("试用期最长可以约定多久？", top_k=3)
    assert results
    assert results[0]["article"] == "第十九条"


def test_search_double_wage_without_written_contract():
    results = get_retriever().search(
        "公司没签书面劳动合同，可以主张二倍工资吗？", top_k=3
    )
    assert results
    articles = {item["article"] for item in results}
    assert "第八十二条" in articles or "第十条" in articles


def test_search_illegal_dismissal_compensation():
    results = get_retriever().search(
        "公司违法辞退，赔偿金怎么算？", top_k=4
    )
    assert results
    articles = {item["article"] for item in results}
    assert "第八十七条" in articles or "第四十七条" in articles


def test_search_overtime_pay():
    results = get_retriever().search("加班费怎么计算？", top_k=3)
    assert results
    assert any(item["article"] == "第四十四条" and "劳动法" in item["law"]
               for item in results)


def test_search_annual_leave_days():
    results = get_retriever().search("工作满十年年假有几天？", top_k=3)
    assert results
    assert results[0]["article"] == "第三条"
    assert results[0]["law"] == "职工带薪年休假条例"


def test_search_returns_empty_for_unrelated_question():
    results = get_retriever().search("今天天气怎么样？", top_k=3)
    assert results == []


def test_search_empty_query_returns_empty():
    assert get_retriever().search("   ") == []


def test_search_respects_top_k():
    results = get_retriever().search("劳动合同解除", top_k=2)
    assert len(results) <= 2


def test_corpus_covers_twelve_statutes():
    laws = {item["law"] for item in overview()["laws"]}
    assert len(laws) >= 12
    for keyword in (
        "劳动合同法实施条例",
        "中华人民共和国劳动法",
        "职工带薪年休假条例",
        "企业职工带薪年休假实施办法",
        "女职工劳动保护特别规定",
        "工资支付暂行规定",
        "最低工资规定",
        "社会保险法",
        "工伤保险条例",
        "劳务派遣暂行规定",
        "劳动争议调解仲裁法",
    ):
        assert any(keyword in law for law in laws)


def test_search_work_injury_commute_accident():
    results = get_retriever().search("上下班途中发生交通事故算工伤吗？", top_k=3)
    assert results
    assert results[0]["article"] == "第十四条"
    assert "工伤保险条例" in results[0]["law"]


def test_search_work_injury_recognition():
    results = get_retriever().search("工伤怎么认定？", top_k=3)
    assert results
    assert results[0]["article"] == "第十四条"
    assert "工伤保险条例" in results[0]["law"]


def test_search_maternity_leave_days():
    results = get_retriever().search("产假多少天？", top_k=3)
    assert results
    assert results[0]["article"] == "第七条"
    assert "女职工劳动保护特别规定" in results[0]["law"]


def test_search_part_time_probation():
    results = get_retriever().search("兼职可以约定试用期吗？", top_k=3)
    assert results
    assert any(item["article"] == "第七十条" for item in results)


def test_search_social_insurance_arrears():
    results = get_retriever().search("公司欠缴社保滞纳金怎么算？", top_k=3)
    assert results
    assert any(
        item["article"] == "第八十六条" and "社会保险法" in item["law"]
        for item in results
    )


def test_search_exact_article_number():
    results = get_retriever().search("劳动合同法第六十六条", top_k=3)
    assert results
    assert results[0]["article"] == "第六十六条"


def test_search_wage_payment_on_termination():
    results = get_retriever().search("离职当天工资要结清吗？", top_k=3)
    assert results
    assert results[0]["article"] == "第九条"
    assert results[0]["law"] == "工资支付暂行规定"


def test_search_minimum_wage_excludes_overtime():
    results = get_retriever().search("最低工资包括加班费吗？", top_k=3)
    assert results
    assert results[0]["article"] == "第十二条"
    assert results[0]["law"] == "最低工资规定"


def test_search_unused_annual_leave_pay():
    results = get_retriever().search("未休年假工资怎么算？", top_k=3)
    assert results
    assert results[0]["article"] == "第十条"
    assert "企业职工带薪年休假实施办法" in results[0]["law"]


def test_search_new_hire_annual_leave_proration():
    results = get_retriever().search("新入职当年年假怎么算？", top_k=3)
    assert results
    assert results[0]["article"] == "第五条"
    assert "企业职工带薪年休假实施办法" in results[0]["law"]


def test_search_work_injury_medical_leave_pay():
    results = get_retriever().search("工伤停工留薪期工资怎么发？", top_k=3)
    assert results
    assert results[0]["article"] == "第三十三条"
    assert "工伤保险条例" in results[0]["law"]


def test_search_uninsured_work_injury():
    results = get_retriever().search("公司没交工伤保险出了工伤谁赔？", top_k=3)
    assert results
    assert results[0]["article"] == "第六十二条"
    assert "工伤保险条例" in results[0]["law"]


def test_search_dispatch_ratio():
    results = get_retriever().search("劳务派遣比例不能超过多少？", top_k=3)
    assert results
    assert results[0]["article"] == "第四条"
    assert results[0]["law"] == "劳务派遣暂行规定"


def test_search_dispatch_work_injury():
    results = get_retriever().search("被派遣劳动者工伤谁负责？", top_k=3)
    assert results
    assert results[0]["article"] == "第十条"
    assert results[0]["law"] == "劳务派遣暂行规定"


def test_search_pregnancy_night_shift():
    results = get_retriever().search("怀孕7个月可以安排夜班吗？", top_k=3)
    assert results
    assert results[0]["article"] == "第六条"
    assert "女职工劳动保护特别规定" in results[0]["law"]


def test_search_arbitration_deadline():
    results = get_retriever().search("劳动争议仲裁多久出结果？", top_k=3)
    assert results
    assert results[0]["article"] == "第四十三条"
    assert "劳动争议调解仲裁法" in results[0]["law"]


def test_search_arbitration_evidence_burden():
    results = get_retriever().search("申请仲裁谁来举证？", top_k=3)
    assert results
    assert results[0]["article"] == "第六条"
    assert "劳动争议调解仲裁法" in results[0]["law"]


def test_search_arbitration_is_free():
    results = get_retriever().search("劳动仲裁要收费吗？", top_k=3)
    assert results
    assert results[0]["article"] == "第五十三条"
    assert "劳动争议调解仲裁法" in results[0]["law"]


def test_search_unemployment_benefit_duration():
    results = get_retriever().search("失业保险金最多领多久？", top_k=3)
    assert results
    assert results[0]["article"] == "第四十六条"
    assert "社会保险法" in results[0]["law"]


def test_search_severance_continuous_years():
    results = get_retriever().search("经济补偿工龄怎么连续计算？", top_k=3)
    assert results
    assert results[0]["article"] == "第十条"
    assert "劳动合同法实施条例" in results[0]["law"]


def test_search_notice_pay_standard():
    results = get_retriever().search("代通知金按什么标准？", top_k=3)
    assert results
    assert results[0]["article"] == "第二十条"
    assert "劳动合同法实施条例" in results[0]["law"]
