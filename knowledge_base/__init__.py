"""本地劳动法知识库。

对外只暴露三个函数：加载文档、获取检索器、按法律维度的概览。
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any, Dict, List, Optional

from .retriever import BM25Retriever, Document, load_documents

DEFAULT_TOP_K = int(os.getenv("RETRIEVAL_TOP_K", "4"))


@lru_cache(maxsize=4)
def get_retriever(path: Optional[str] = None) -> BM25Retriever:
    """返回进程内缓存的检索器，避免每次问答都重建索引。"""
    return BM25Retriever(load_documents(path))


def get_documents(path: Optional[str] = None) -> List[Document]:
    return get_retriever(path).documents


def overview(path: Optional[str] = None) -> Dict[str, Any]:
    """按法律名称聚合，返回知识库覆盖范围，供界面与工具使用。"""
    grouped: Dict[str, List[Dict[str, str]]] = {}
    for doc in get_documents(path):
        grouped.setdefault(doc.law, []).append({
            "article": doc.article,
            "title": doc.title,
            "category": doc.category,
        })
    return {
        "total_articles": len(get_documents(path)),
        "laws": [
            {"law": law, "count": len(items), "articles": items}
            for law, items in grouped.items()
        ],
    }


__all__ = [
    "BM25Retriever",
    "Document",
    "DEFAULT_TOP_K",
    "get_retriever",
    "get_documents",
    "overview",
    "load_documents",
]
