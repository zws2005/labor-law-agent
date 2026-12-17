"""本地法规知识库检索。

采用纯 Python 实现的 BM25（Okapi），针对中文做字符二元组切分，并加入
少量领域同义词扩展。选择该方案而不是向量数据库的原因见
``docs/架构设计.md`` 的「关键设计决策」：零额外依赖、启动快、可解释，
适合小规模、强术语的法规语料。
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

CJK_RUN_RE = re.compile(r"[一-鿿]+")
TOKEN_RE = re.compile(r"[一-鿿]+|[a-z0-9]+")
ARTICLE_NO_RE = re.compile(r"第[一二三四五六七八九十百零〇\d]+条")

# 查询同义词扩展：用户口语 -> 法规用语。命中左侧词时，把右侧词的
# 分词结果追加到查询中，提高召回率。
QUERY_EXPANSIONS: Dict[str, List[str]] = {
    "辞退": ["解除劳动合同", "单方解除"],
    "开除": ["解除劳动合同", "严重违反规章制度"],
    "解雇": ["解除劳动合同"],
    "炒鱿鱼": ["解除劳动合同"],
    "裁员": ["经济性裁员", "裁减人员"],
    "离职": ["解除劳动合同", "劳动合同终止"],
    "赔偿": ["赔偿金", "经济补偿"],
    "赔付": ["赔偿金"],
    "双倍工资": ["二倍工资"],
    "两倍工资": ["二倍工资"],
    "二倍工资": ["二倍工资"],
    "不签合同": ["未订立书面劳动合同", "书面劳动合同"],
    "没签合同": ["未订立书面劳动合同", "书面劳动合同"],
    "不交社保": ["未依法缴纳社会保险费", "社会保险"],
    "没交社保": ["未依法缴纳社会保险费", "社会保险"],
    "五险": ["社会保险"],
    "社保": ["社会保险"],
    "加班费": ["加班工资", "延长工作时间"],
    "加班工资": ["加班工资", "延长工作时间"],
    "年假": ["年休假"],
    "带薪年假": ["年休假"],
    "未休年假": ["未休年休假", "年休假工资报酬"],
    "代通知金": ["额外支付一个月工资", "上一个月的工资标准"],
    "停工留薪": ["停工留薪期", "原工资福利待遇"],
    "工伤期间": ["停工留薪期", "原工资福利待遇"],
    "竞业协议": ["竞业限制"],
    "保密协议": ["保密", "竞业限制"],
    "试用": ["试用期"],
    "n+1": ["无过失性辞退", "代通知金", "额外支付一个月工资"],
    "n＋1": ["无过失性辞退", "代通知金", "额外支付一个月工资"],
    "2n": ["违法解除", "赔偿金"],
    "仲裁": ["劳动争议仲裁"],
    "起诉": ["劳动争议仲裁", "向人民法院起诉"],
    "举证": ["举证责任", "证据"],
    "出结果": ["审理期限"],
    "孕": ["孕期", "产期", "哺乳期"],
    "产假": ["女职工", "98天"],
    "失业金": ["失业保险金"],
    "兼职": ["非全日制用工"],
    "小时工": ["非全日制用工"],
    "调岗": ["变更劳动合同", "工作岗位"],
    "降薪": ["变更劳动合同", "劳动报酬"],
    "派遣": ["劳务派遣"],
}

MIN_SCORE = 1.2


def tokenize(text: str) -> List[str]:
    """把中英文混合文本切成检索词。

    中文按字符二元组切分（单字串保留单字），英文与数字按连续串切分。
    二元组能在不引入分词词典的前提下兼顾召回与精度。
    """
    text = (text or "").lower()
    tokens: List[str] = []
    for match in TOKEN_RE.finditer(text):
        segment = match.group()
        if CJK_RUN_RE.fullmatch(segment):
            if len(segment) == 1:
                tokens.append(segment)
            else:
                tokens.extend(segment[i:i + 2] for i in range(len(segment) - 1))
        else:
            tokens.append(segment)
    return tokens


def expand_query(query: str) -> List[str]:
    tokens = tokenize(query)
    lowered = (query or "").lower()
    for key, expansions in QUERY_EXPANSIONS.items():
        if key in lowered:
            for phrase in expansions:
                tokens.extend(tokenize(phrase))
    return tokens


def extract_article_no(query: str) -> Optional[str]:
    match = ARTICLE_NO_RE.search(query or "")
    return match.group() if match else None


@dataclass
class Document:
    id: str
    law: str
    article: str
    title: str
    category: str
    keywords: List[str]
    text: str

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Document":
        return cls(
            id=str(data["id"]),
            law=str(data["law"]),
            article=str(data["article"]),
            title=str(data["title"]),
            category=str(data.get("category", "")),
            keywords=[str(k) for k in data.get("keywords", [])],
            text=str(data["text"]),
        )

    @property
    def source(self) -> str:
        return f"《{self.law}》{self.article}"

    def to_dict(self, score: Optional[float] = None) -> Dict[str, Any]:
        result = {
            "id": self.id,
            "law": self.law,
            "article": self.article,
            "title": self.title,
            "category": self.category,
            "text": self.text,
            "source": self.source,
        }
        if score is not None:
            result["score"] = round(score, 4)
        return result


class BM25Retriever:
    """小规模中文法规语料的 BM25 检索器。"""

    def __init__(self, documents: Iterable[Document], k1: float = 1.5,
                 b: float = 0.75) -> None:
        self.documents: List[Document] = list(documents)
        if not self.documents:
            raise ValueError("知识库为空，无法初始化检索器")
        self.k1 = k1
        self.b = b

        # 标题与关键词重复一次，相当于给它们更高的字段权重。
        self._doc_tokens: List[List[str]] = []
        for doc in self.documents:
            weighted = (
                f"{doc.title} {doc.title} "
                f"{' '.join(doc.keywords)} {' '.join(doc.keywords)} {doc.text}"
            )
            self._doc_tokens.append(tokenize(weighted))

        self._doc_len = [len(tokens) for tokens in self._doc_tokens]
        self._avgdl = sum(self._doc_len) / len(self._doc_len)
        self._doc_freq: Counter = Counter()
        for tokens in self._doc_tokens:
            self._doc_freq.update(set(tokens))

    def _idf(self, token: str) -> float:
        total = len(self.documents)
        df = self._doc_freq.get(token, 0)
        return math.log(1.0 + (total - df + 0.5) / (df + 0.5))

    def _score(self, query_tokens: List[str], index: int) -> float:
        tokens = self._doc_tokens[index]
        freq = Counter(tokens)
        doc_len = self._doc_len[index]
        score = 0.0
        for token in query_tokens:
            tf = freq.get(token, 0)
            if not tf:
                continue
            idf = self._idf(token)
            norm = tf * (self.k1 + 1) / (
                tf + self.k1 * (1 - self.b + self.b * doc_len / self._avgdl)
            )
            score += idf * norm
        return score

    def search(self, query: str, top_k: int = 4,
               min_score: float = MIN_SCORE) -> List[Dict[str, Any]]:
        query = (query or "").strip()
        if not query:
            return []
        top_k = max(1, min(int(top_k), 10))
        query_tokens = expand_query(query)
        if not query_tokens:
            return []

        article_no = extract_article_no(query)
        scored: List[tuple[float, int]] = []
        for index, doc in enumerate(self.documents):
            score = self._score(query_tokens, index)
            if article_no and doc.article == article_no:
                score += 20.0
            # 查询明确提到法律名称时，给对应来源小幅加权。
            short_law = doc.law.replace("中华人民共和国", "")
            if short_law and short_law in query:
                score += 1.0
            if score >= min_score:
                scored.append((score, index))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            self.documents[index].to_dict(score=score)
            for score, index in scored[:top_k]
        ]


def load_documents(path: Optional[str] = None) -> List[Document]:
    default_path = Path(__file__).parent / "data" / "labor_law.json"
    data_path = Path(path) if path else default_path
    with data_path.open(encoding="utf-8") as fh:
        raw = json.load(fh)
    if not isinstance(raw, list):
        raise ValueError("知识库文件格式错误：根节点应为数组")
    return [Document.from_dict(item) for item in raw]
