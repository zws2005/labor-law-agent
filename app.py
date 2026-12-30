"""劳法智答 · Streamlit 前端。

启动：
    streamlit run app.py

界面包含三个页签：智能问答（核心闭环）、知识库浏览、使用说明。
所有模型调用失败都只影响当前回答，不会让页面崩溃。
"""

from __future__ import annotations

import base64
import html
import json
import mimetypes
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import streamlit as st  # noqa: E402

from agents.core import (  # noqa: E402
    AgentConfig,
    AgentError,
    build_agent,
    load_dotenv,
)
from agents.prompts import DISCLAIMER  # noqa: E402
from knowledge_base import get_documents, get_retriever, overview  # noqa: E402
from tools import build_default_registry  # noqa: E402

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent
ASSETS_DIR = PROJECT_ROOT / "assets"
FAVICON_PATH = ASSETS_DIR / "favicon.png"

st.set_page_config(
    page_title="劳法智答 · 企业劳动法合规助手",
    page_icon=str(FAVICON_PATH) if FAVICON_PATH.exists() else "⚖️",
    layout="wide",
)

st.markdown(
    """
    <style>
    :root {
        --ink: #0f172a;
        --muted: #64748b;
        --line: #e2e8f0;
        --paper: #ffffff;
        --brand: #0f766e;
        --brand-soft: #ccfbf1;
        --amber: #b45309;
        --amber-soft: #fff7ed;
        --danger: #b91c1c;
    }
    html, body, [class*="css"] {
        font-family: "Noto Sans SC", "Microsoft YaHei", "PingFang SC",
                     system-ui, -apple-system, sans-serif;
    }
    .stApp {
        background:
            radial-gradient(1100px 520px at 8% -8%, #e0f2fe 0%, transparent 55%),
            radial-gradient(900px 480px at 96% 0%, #ccfbf1 0%, transparent 48%),
            #f6f8fb;
        cursor: default;
    }
    /* 浅色 / 深色切换时颜色平滑过渡，避免瞬间跳变 */
    .stApp, .stApp * {
        transition: background-color 0.32s ease, color 0.32s ease,
                    border-color 0.32s ease, box-shadow 0.32s ease;
    }
    /* 仅输入控件显示文本输入光标，其余区域保持箭头 */
    input:not([type="checkbox"]):not([type="radio"]):not([type="range"]):not([type="file"]),
    textarea,
    [contenteditable="true"] {
        cursor: text;
    }
    button, a, summary,
    [role="button"], [role="tab"], [role="option"], [role="combobox"],
    [data-baseweb="select"] *,
    [data-testid="stExpander"] summary * {
        cursor: pointer;
    }
    .block-container {
        max-width: 1180px;
        padding-top: 4rem;
        padding-bottom: 2.5rem;
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #ffffff 0%, #f2f6f8 100%);
        border-right: 1px solid var(--line);
    }
    [data-testid="stSidebar"] .block-container {
        padding-top: 1.1rem;
    }
    h1, h2, h3 { color: var(--ink); letter-spacing: -0.02em; }
    p, li { color: #334155; }

    /* ---------- Hero ---------- */
    .hero {
        position: relative;
        overflow: hidden;
        display: grid;
        grid-template-columns: 1.45fr 0.85fr;
        gap: 24px;
        align-items: center;
        border-radius: 26px;
        padding: 36px 40px;
        margin-bottom: 16px;
        color: #f8fafc;
        background: linear-gradient(135deg, #0b1220 0%, #113a38 55%, #0f766e 100%);
        box-shadow: 0 24px 60px rgba(15, 23, 42, 0.18);
    }
    .hero:before {
        content: "";
        position: absolute;
        inset: 0;
        background:
            radial-gradient(circle at 86% 18%, rgba(45, 212, 191, 0.35), transparent 44%),
            radial-gradient(circle at 18% 92%, rgba(59, 130, 246, 0.24), transparent 42%);
        pointer-events: none;
    }
    .hero > * { position: relative; z-index: 1; }
    .hero-kicker {
        display: flex;
        align-items: center;
        gap: 10px;
        color: #99f6e4;
        font-size: 0.74rem;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        font-weight: 600;
    }
    .hero-logo { width: 42px; height: 42px; object-fit: contain; }
    .hero-logo-fallback {
        width: 42px; height: 42px;
        display: inline-flex; align-items: center; justify-content: center;
        border-radius: 13px;
        background: #f59e0b;
        color: #0b1220;
        font-weight: 800;
        font-size: 1.2rem;
    }
    .hero-title {
        margin: 14px 0 10px;
        color: #ffffff;
        font-size: 2.7rem;
        line-height: 1.08;
        font-weight: 800;
        letter-spacing: -0.03em;
    }
    .hero-title span {
        display: inline-block;
        margin-left: 12px;
        color: #99f6e4;
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        vertical-align: middle;
    }
    .hero-sub {
        max-width: 660px;
        color: #cbd5e1;
        font-size: 0.98rem;
        line-height: 1.85;
    }
    .hero-pills { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 18px; }
    .hero-pill {
        border: 1px solid rgba(255, 255, 255, 0.18);
        background: rgba(255, 255, 255, 0.08);
        color: #e2e8f0;
        padding: 5px 11px;
        border-radius: 999px;
        font-size: 0.76rem;
    }
    .hero-stats { display: flex; gap: 30px; margin-top: 24px; }
    .hero-stat b { display: block; color: #ffffff; font-size: 1.45rem; line-height: 1.1; }
    .hero-stat span { color: #94a3b8; font-size: 0.74rem; }
    .hero-art-wrap { display: flex; justify-content: center; }
    .hero-art {
        width: 100%;
        max-height: 245px;
        object-fit: contain;
        filter: drop-shadow(0 18px 30px rgba(0, 0, 0, 0.25));
    }
    .hero-art-fallback {
        position: relative;
        width: 100%;
        height: 210px;
    }
    .art-card {
        position: absolute;
        width: 178px;
        padding: 14px 16px;
        border-radius: 16px;
        background: rgba(255, 255, 255, 0.94);
        color: #0f172a;
        box-shadow: 0 16px 34px rgba(2, 6, 23, 0.28);
        border: 1px solid rgba(255, 255, 255, 0.7);
    }
    .art-card span { display: block; color: #64748b; font-size: 0.7rem; }
    .art-card b { display: block; margin-top: 4px; font-size: 1rem; }
    .art-card-a { top: 6px; left: 2%; transform: rotate(-4deg); }
    .art-card-b { top: 66px; right: 0; transform: rotate(3deg); }
    .art-card-c { bottom: 0; left: 14%; transform: rotate(-1deg); }

    .notice {
        background: var(--amber-soft);
        border: 1px solid #fed7aa;
        border-left: 4px solid #f59e0b;
        padding: 11px 15px;
        border-radius: 12px;
        color: #7c2d12;
        font-size: 0.84rem;
        margin: 4px 0 18px;
    }

    /* ---------- Tabs / buttons / expander ---------- */
    [data-testid="stTabs"] [role="tablist"] {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        width: fit-content;
        background: rgba(255, 255, 255, 0.72);
        border: 1px solid var(--line);
        border-radius: 14px;
        padding: 6px;
    }
    [data-testid="stTab"] {
        height: 38px;
        border-radius: 9px;
        padding: 0 17px;
        color: #475569;
        font-weight: 600;
        cursor: pointer;
        transition: background 0.16s ease, color 0.16s ease;
    }
    [data-testid="stTab"]:hover {
        background: #f0fdfa;
        color: var(--brand);
    }
    [data-testid="stTab"][aria-selected="true"] {
        background: var(--brand);
        color: #ffffff;
    }
    [data-testid="stTab"][aria-selected="true"] p { color: #ffffff; }
    [data-testid="stTab"] .react-aria-SelectionIndicator { display: none; }
    [data-baseweb="tab-highlight"], [data-baseweb="tab-border"] { display: none; }

    .stButton > button {
        border-radius: 12px;
        border: 1px solid #dbe3ea;
        background: #ffffff;
        color: var(--ink);
        font-weight: 500;
        padding: 0.55rem 0.8rem;
        transition: all 0.18s ease;
        text-align: left;
    }
    .stButton > button:hover {
        border-color: var(--brand);
        color: var(--brand);
        transform: translateY(-1px);
        box-shadow: 0 8px 18px rgba(15, 118, 110, 0.12);
    }
    [data-testid="stExpander"] {
        border: 1px solid var(--line);
        border-radius: 14px;
        background: var(--paper);
        overflow: hidden;
    }
    [data-testid="stExpander"] summary { font-weight: 600; color: var(--ink); }
    [data-testid="stMetric"] {
        background: var(--paper);
        border: 1px solid var(--line);
        border-radius: 14px;
        padding: 12px 16px;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
    }
    [data-testid="stMetricValue"] { color: var(--brand); }
    .stTextInput input, .stSelectbox [data-baseweb="select"] > div {
        border-radius: 10px;
    }

    /* ---------- Chat ---------- */
    [data-testid="stChatMessage"] {
        background: rgba(255, 255, 255, 0.92);
        border: 1px solid var(--line);
        border-radius: 18px;
        padding: 16px 20px;
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.05);
        margin-bottom: 12px;
    }
    [data-testid="stChatMessage"] p { line-height: 1.75; }
    [data-testid="stChatInput"] { border-radius: 16px; }

    /* ---------- Custom blocks ---------- */
    .section-heading {
        display: flex;
        align-items: center;
        gap: 10px;
        margin: 22px 0 12px;
        color: var(--ink);
        font-size: 1.1rem;
        font-weight: 800;
    }
    .section-heading:before {
        content: "";
        width: 6px;
        height: 22px;
        border-radius: 3px;
        background: linear-gradient(180deg, #0f766e, #2dd4bf);
    }
    .feature-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 14px;
    }
    .feature-card {
        background: var(--paper);
        border: 1px solid var(--line);
        border-radius: 16px;
        padding: 18px 18px 16px;
        box-shadow: 0 8px 22px rgba(15, 23, 42, 0.04);
    }
    .feature-card h3 { margin: 10px 0 6px; font-size: 0.98rem; }
    .feature-card p { margin: 0; color: var(--muted); font-size: 0.84rem; line-height: 1.7; }
    .feature-icon {
        width: 42px; height: 42px;
        display: inline-flex; align-items: center; justify-content: center;
        border-radius: 12px;
        background: var(--brand-soft);
        color: var(--brand);
        font-weight: 800;
        font-size: 1rem;
    }
    .feature-icon-img { width: 26px; height: 26px; object-fit: contain; }

    .steps { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
    .step {
        position: relative;
        background: var(--paper);
        border: 1px solid var(--line);
        border-radius: 14px;
        padding: 16px;
    }
    .step b { color: var(--brand); font-size: 0.78rem; letter-spacing: 0.08em; }
    .step h3 { margin: 6px 0 4px; font-size: 0.95rem; }
    .step p { margin: 0; color: var(--muted); font-size: 0.8rem; line-height: 1.65; }

    .empty-state {
        display: grid;
        grid-template-columns: 1.15fr 0.85fr;
        gap: 22px;
        align-items: center;
        background: linear-gradient(135deg, #ffffff 0%, #f0fdfa 100%);
        border: 1px solid #ccfbf1;
        border-radius: 20px;
        padding: 26px 30px;
        margin: 6px 0 12px;
    }
    .empty-kicker { color: var(--brand); font-size: 0.74rem; font-weight: 700; letter-spacing: 0.12em; }
    .empty-state h2 { margin: 8px 0 6px; font-size: 1.35rem; }
    .empty-state p { margin: 0; color: var(--muted); font-size: 0.87rem; line-height: 1.8; }
    .empty-art { width: 100%; max-height: 190px; object-fit: contain; }
    .empty-art-fallback {
        display: flex; flex-direction: column; align-items: center; justify-content: center;
        height: 170px; border-radius: 16px;
        background: radial-gradient(circle at 50% 35%, #ccfbf1, #ffffff 70%);
        border: 1px dashed #99f6e4;
        color: var(--brand);
    }
    .empty-art-fallback span { font-size: 2.4rem; font-weight: 800; line-height: 1; }
    .empty-art-fallback b { margin-top: 8px; font-size: 0.9rem; }
    .empty-art-fallback small { margin-top: 4px; color: var(--muted); font-size: 0.74rem; }
    .example-label {
        margin: 4px 0 8px;
        color: var(--muted);
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.06em;
    }

    .answer-meta { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
    .answer-badge {
        display: inline-block;
        padding: 3px 9px;
        border-radius: 999px;
        background: #f0fdfa;
        border: 1px solid #ccfbf1;
        color: #0f766e;
        font-size: 0.7rem;
        font-weight: 600;
    }
    .citation-strip {
        display: flex; flex-wrap: wrap; align-items: center; gap: 7px;
        margin: 4px 0 8px;
    }
    .citation-label { color: var(--muted); font-size: 0.72rem; font-weight: 700; letter-spacing: 0.08em; }
    .citation-chip {
        display: inline-block;
        padding: 4px 9px;
        border-radius: 7px;
        background: var(--amber-soft);
        border: 1px solid #fed7aa;
        color: #92400e;
        font-size: 0.72rem;
        font-weight: 600;
    }
    .source-card {
        background: #f8fafc;
        border: 1px solid var(--line);
        border-left: 4px solid var(--brand);
        border-radius: 12px;
        padding: 14px 16px;
        margin: 8px 0;
    }
    .source-head { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
    .source-law { color: var(--brand); font-size: 0.78rem; font-weight: 700; }
    .source-article { color: var(--ink); font-size: 0.82rem; font-weight: 700; }
    .source-score { margin-left: auto; color: var(--muted); font-size: 0.7rem; }
    .source-title { margin: 5px 0 6px; color: var(--ink); font-size: 0.88rem; font-weight: 600; }
    .source-category {
        margin-left: 8px; padding: 1px 7px; border-radius: 999px;
        background: #e2e8f0; color: #475569; font-size: 0.66rem; font-weight: 500;
    }
    .source-text { color: #475569; font-size: 0.82rem; line-height: 1.8; }

    .trace-head { display: flex; align-items: center; gap: 8px; margin-bottom: 2px; }
    .trace-dot { width: 8px; height: 8px; border-radius: 50%; background: #94a3b8; }
    .trace-dot.ok { background: #10b981; }
    .trace-dot.fail { background: #ef4444; }
    .trace-time { color: var(--muted); font-size: 0.72rem; }
    .trace-status {
        margin-left: auto; padding: 2px 8px; border-radius: 999px;
        background: #f1f5f9; color: #475569; font-size: 0.68rem; font-weight: 600;
    }
    .trace-status.ok { background: #ecfdf5; color: #047857; }
    .trace-status.fail { background: #fef2f2; color: var(--danger); }

    .law-header {
        display: flex; align-items: center; gap: 10px;
        margin: 18px 0 8px;
        color: var(--ink); font-size: 0.98rem; font-weight: 800;
    }
    .law-header:before {
        content: ""; width: 4px; height: 18px; border-radius: 2px;
        background: linear-gradient(180deg, #0f766e, #2dd4bf);
    }
    .law-count {
        margin-left: auto; padding: 2px 9px; border-radius: 999px;
        background: #f1f5f9; color: var(--muted); font-size: 0.7rem; font-weight: 500;
    }

    .boundary-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
    .boundary-card {
        background: var(--paper); border: 1px solid var(--line);
        border-radius: 16px; padding: 18px 20px;
    }
    .boundary-card.do { border-top: 4px solid #10b981; }
    .boundary-card.dont { border-top: 4px solid #f59e0b; }
    .boundary-card h3 { margin: 0 0 8px; font-size: 0.96rem; }
    .boundary-card ul { margin: 0; padding-left: 1.1rem; }
    .boundary-card li { color: #475569; font-size: 0.84rem; line-height: 1.8; }

    .tech-row { display: flex; flex-wrap: wrap; gap: 8px; }
    .tech-pill {
        padding: 5px 11px; border-radius: 999px;
        background: #ffffff; border: 1px solid var(--line);
        color: #334155; font-size: 0.76rem;
    }

    /* ---------- Sidebar ---------- */
    .sidebar-brand { display: flex; align-items: center; gap: 11px; margin-bottom: 14px; }
    .sidebar-logo { width: 40px; height: 40px; object-fit: contain; }
    .sidebar-mark {
        width: 40px; height: 40px; display: inline-flex; align-items: center;
        justify-content: center; border-radius: 12px;
        background: linear-gradient(135deg, #0f766e, #14b8a6);
        color: #ffffff; font-weight: 800; font-size: 1.05rem;
    }
    .sidebar-name { color: var(--ink); font-size: 1.02rem; font-weight: 800; line-height: 1.2; }
    .sidebar-sub { color: var(--muted); font-size: 0.68rem; margin-top: 2px; }
    .sidebar-label {
        margin: 4px 0 8px;
        color: var(--muted);
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 0.1em;
        text-transform: uppercase;
    }
    .status-card {
        display: flex; align-items: center; gap: 8px;
        padding: 9px 12px; border-radius: 10px;
        font-size: 0.78rem; font-weight: 500;
        background: #ecfdf5; border: 1px solid #a7f3d0; color: #047857;
    }
    .status-card.warn { background: #fffbeb; border-color: #fde68a; color: #92400e; }
    .status-dot { width: 8px; height: 8px; border-radius: 50%; background: #10b981; }
    .status-card.warn .status-dot { background: #f59e0b; }

    .footer {
        margin-top: 28px;
        padding-top: 16px;
        border-top: 1px solid var(--line);
        text-align: center;
        color: #94a3b8;
        font-size: 0.74rem;
    }

    @media (max-width: 900px) {
        .hero { grid-template-columns: 1fr; padding: 26px 24px; }
        .hero-art-wrap { display: none; }
        .hero-title { font-size: 2.15rem; }
        .feature-grid, .steps { grid-template-columns: 1fr; }
        .empty-state { grid-template-columns: 1fr; }
        .empty-visual { display: none; }
        .boundary-grid { grid-template-columns: 1fr; }
    }
    @media (max-width: 700px) {
        [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
        [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
            flex: 1 1 100%;
            width: 100%;
            min-width: 100%;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

THEME_OPTIONS = {"浅色": "light", "深色": "dark"}

DARK_THEME_CSS = """
    <style>
    /* LABOR_LAW_DARK_THEME */
    .stApp {
        --ink: #f1f5f9;
        --muted: #94a3b8;
        --line: #243044;
        --paper: #111a2c;
        --brand: #5eead4;
        --brand-soft: rgba(45, 212, 191, 0.14);
        --amber: #fbbf24;
        --amber-soft: rgba(180, 83, 9, 0.2);
        --danger: #f87171;
        background:
            radial-gradient(1100px 520px at 8% -8%, rgba(14, 116, 144, 0.32) 0%, transparent 55%),
            radial-gradient(900px 480px at 96% 0%, rgba(13, 148, 136, 0.24) 0%, transparent 48%),
            #080e1a;
        color: #e2e8f0;
    }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stHeader"] button, [data-testid="stHeader"] span { color: #cbd5e1 !important; }
    h1, h2, h3 { color: var(--ink); }
    p, li { color: #cbd5e1; }
    a { color: #5eead4; }
    [data-testid="stCaptionContainer"],
    [data-testid="stCaptionContainer"] p { color: #94a3b8 !important; }
    [data-testid="stWidgetLabel"] p, label p { color: #cbd5e1; }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0d1626 0%, #0a1220 100%);
        border-right: 1px solid #1e293b;
    }
    [data-testid="stSidebar"] hr, .stApp hr { border-color: #243044; }

    /* 输入控件 */
    [data-testid="stTextInputRootElement"] {
        background-color: #0f1a2e !important;
        border-color: #334155 !important;
    }
    [data-testid="stTextInputField"] {
        color: #e2e8f0 !important;
        -webkit-text-fill-color: #e2e8f0;
        caret-color: #5eead4;
    }
    [data-testid="stTextInputField"]::placeholder { color: #64748b; }
    [data-testid="stSelectbox"] div[role="group"] {
        background-color: #0f1a2e !important;
        border-color: #334155 !important;
    }
    [data-testid="stSelectbox"] input[role="combobox"] {
        color: #e2e8f0 !important;
        -webkit-text-fill-color: #e2e8f0;
        caret-color: #5eead4;
    }
    [data-testid="stSelectbox"] input[role="combobox"]::placeholder { color: #64748b; }
    [data-testid="stSelectbox"] button { color: #94a3b8 !important; }
    .react-aria-Popover, [role="listbox"] {
        background-color: #111a2c !important;
        border-color: #334155 !important;
        color: #e2e8f0 !important;
    }
    [role="option"] { color: #e2e8f0 !important; }
    [role="option"]:hover, [role="option"][data-focused="true"],
    [role="option"][data-selected="true"], [role="option"][aria-selected="true"] {
        background-color: #1e293b !important;
        color: #5eead4 !important;
    }
    [data-testid="stButtonGroup"] [role="radiogroup"] {
        background: #0f1a2e;
        border: 1px solid #334155;
        border-radius: 10px;
        padding: 3px;
    }
    [data-testid="stButtonGroup"] button {
        color: #94a3b8 !important;
        background: transparent !important;
        border-radius: 7px;
    }
    [data-testid="stButtonGroup"] button[data-selected="true"] {
        background: #0f766e !important;
        color: #ffffff !important;
    }
    [data-testid="stButtonGroup"] button[data-selected="true"] p { color: #ffffff !important; }
    [data-testid="stChatInput"] { background: transparent !important; }
    [data-testid="stChatInput"] > div {
        background-color: #0f1a2e !important;
        border-color: #334155 !important;
    }
    [data-testid="stChatInputTextArea"] {
        color: #e2e8f0 !important;
        -webkit-text-fill-color: #e2e8f0;
        caret-color: #5eead4;
    }
    [data-testid="stChatInputTextArea"]::placeholder { color: #64748b; }
    [data-testid="stChatInputSubmitButton"] { color: #5eead4 !important; }
    [data-testid="stChatInputSubmitButton"]:disabled { color: #475569 !important; }

    /* 提示、标签页、按钮、卡片 */
    .notice {
        background: rgba(180, 83, 9, 0.18);
        border-color: rgba(245, 158, 11, 0.35);
        border-left-color: #f59e0b;
        color: #fcd34d;
    }
    .hero {
        background: linear-gradient(135deg, #060b14 0%, #0e2f2c 55%, #0d5f58 100%);
        border: 1px solid rgba(94, 234, 212, 0.14);
        box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45);
    }
    [data-testid="stTabs"] [role="tablist"] {
        background: rgba(15, 23, 42, 0.78);
        border-color: var(--line);
    }
    [data-testid="stTab"], [data-testid="stTab"] p { color: #94a3b8; }
    [data-testid="stTab"]:hover { background: rgba(45, 212, 191, 0.12); color: #5eead4; }
    [data-testid="stTab"]:hover p { color: #5eead4; }
    [data-testid="stTab"][aria-selected="true"] { background: #0f766e; color: #ffffff; }
    [data-testid="stTab"][aria-selected="true"] p { color: #ffffff; }
    .stButton > button {
        background: #111a2c;
        border-color: #334155;
        color: #e2e8f0;
    }
    .stButton > button p { color: inherit; }
    .stButton > button:hover {
        border-color: var(--brand);
        color: var(--brand);
        box-shadow: 0 8px 18px rgba(45, 212, 191, 0.14);
    }
    [data-testid="stExpander"] {
        background: var(--paper);
        border-color: var(--line);
    }
    [data-testid="stExpander"] details { background: transparent !important; }
    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary:hover {
        background-color: #111a2c !important;
        color: var(--ink) !important;
    }
    [data-testid="stExpander"] summary:hover { background-color: #16233a !important; }
    [data-testid="stExpander"] summary p,
    [data-testid="stExpander"] summary span,
    [data-testid="stExpander"] summary div { color: var(--ink) !important; }
    [data-testid="stExpanderDetails"] { background: transparent; }
    [data-testid="stMetric"] {
        background: var(--paper);
        border-color: var(--line);
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.22);
    }
    [data-testid="stMetricLabel"] p { color: var(--muted) !important; }
    [data-testid="stMetricValue"], [data-testid="stMetricValue"] p { color: var(--brand) !important; }
    [data-testid="stChatMessage"] {
        background: rgba(17, 26, 44, 0.92);
        border-color: var(--line);
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.28);
    }
    [data-testid="stAlert"], [data-testid="stAlertContainer"], [data-baseweb="notification"] {
        background-color: #111a2c !important;
        border: 1px solid #334155 !important;
        color: #e2e8f0 !important;
    }
    [data-testid="stAlert"] p, [data-testid="stAlertContainer"] p,
    [data-baseweb="notification"] p { color: #e2e8f0 !important; }

    /* 自定义内容块 */
    .empty-state {
        background: linear-gradient(135deg, #111a2c 0%, #0d2527 100%);
        border-color: #1e4b4a;
    }
    .empty-art-fallback {
        background: radial-gradient(circle at 50% 35%, #123a3b, #0f1a2e 70%);
        border-color: #2a5d5b;
    }
    .answer-badge {
        background: rgba(45, 212, 191, 0.12);
        border-color: rgba(45, 212, 191, 0.3);
        color: #5eead4;
    }
    .citation-chip { border-color: rgba(251, 191, 36, 0.35); color: #fcd34d; }
    .source-card { background: #0f1a2e; }
    .source-text { color: #cbd5e1; }
    .source-category { background: #1e293b; color: #cbd5e1; }
    .trace-status { background: #1e293b; color: #cbd5e1; }
    .trace-status.ok { background: rgba(16, 185, 129, 0.16); color: #6ee7b7; }
    .trace-status.fail { background: rgba(239, 68, 68, 0.16); color: #fca5a5; }
    .law-count { background: #1e293b; }
    .boundary-card li { color: #cbd5e1; }
    .tech-pill { background: #111a2c; color: #cbd5e1; }
    .status-card {
        background: rgba(16, 185, 129, 0.14);
        border-color: rgba(16, 185, 129, 0.35);
        color: #6ee7b7;
    }
    .status-card.warn {
        background: rgba(245, 158, 11, 0.14);
        border-color: rgba(245, 158, 11, 0.35);
        color: #fcd34d;
    }
    </style>
"""

# 始终渲染深色样式（默认 disabled），由下方脚本即时开关：
# 切换主题时不增删节点，避免 Streamlit 重排导致"像重新加载页面"。
st.markdown(DARK_THEME_CSS, unsafe_allow_html=True)
st.html(
    """
    <script>
    (function () {
      if (window.__laborThemeBridge) return;
      window.__laborThemeBridge = true;
      var MARKER = "LABOR_LAW_DARK_THEME";

      function findDarkStyle() {
        var styles = document.querySelectorAll("style");
        for (var i = 0; i < styles.length; i++) {
          if (styles[i].textContent.indexOf(MARKER) !== -1) return styles[i];
        }
        return null;
      }
      function selectedLabel() {
        var btn = document.querySelector(
          '[data-testid="stButtonGroup"] button[data-selected="true"]'
        );
        return btn ? btn.textContent.trim() : null;
      }
      function apply(dark) {
        var style = findDarkStyle();
        if (style) style.disabled = !dark;
        document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
      }
      function sync() {
        var label = selectedLabel();
        if (label === "深色") apply(true);
        else if (label === "浅色") apply(false);
      }
      sync();

      document.addEventListener("click", function (event) {
        var target = event.target;
        var btn = target && target.closest
          ? target.closest('[data-testid="stButtonGroup"] button')
          : null;
        if (!btn) return;
        var label = btn.textContent.trim();
        if (label === "深色") apply(true);
        else if (label === "浅色") apply(false);
      }, true);

      var pending = false;
      new MutationObserver(function () {
        if (pending) return;
        pending = true;
        requestAnimationFrame(function () {
          pending = false;
          sync();
        });
      }).observe(document.body, {
        childList: true,
        subtree: true,
        attributes: true,
        attributeFilter: ["data-selected"]
      });
    })();
    </script>
    """,
    unsafe_allow_javascript=True,
)

EXAMPLE_QUESTIONS = [
    "公司没和我签书面劳动合同，可以主张二倍工资吗？",
    "试用期最长可以约定多久？试用期工资有什么要求？",
    "工作 2 年半、月薪 10000 元，公司违法辞退，赔偿金怎么算？",
    "月薪 21750 元，工作日加班 8 小时、法定节假日加班 3 小时，加班费多少？",
]

BACKEND_OPTIONS = {
    "ms_agent（ModelScope-Agent，默认）": "ms_agent",
    "openai_compat（DashScope 兼容端点）": "openai_compat",
}
BACKEND_KEYS = list(BACKEND_OPTIONS.values())
DEFAULT_BACKEND = os.getenv("AGENT_BACKEND", "ms_agent")
DEFAULT_BACKEND_INDEX = (
    BACKEND_KEYS.index(DEFAULT_BACKEND) if DEFAULT_BACKEND in BACKEND_KEYS else 0
)


@st.cache_data(show_spinner=False)
def _asset_data_uri(path_str: str, mtime: float) -> str:
    path = Path(path_str)
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def asset_data_uri(filename: str) -> str:
    path = ASSETS_DIR / filename
    if not path.exists():
        return ""
    return _asset_data_uri(str(path), path.stat().st_mtime)


def asset_img(filename: str, css_class: str, alt: str = "") -> str:
    uri = asset_data_uri(filename)
    if not uri:
        return ""
    return f'<img class="{css_class}" src="{uri}" alt="{html.escape(alt)}">'


def assistant_avatar():
    path = ASSETS_DIR / "avatar-assistant.png"
    return str(path) if path.exists() else "⚖️"


def feature_icon(filename: str, fallback: str) -> str:
    uri = asset_data_uri(filename)
    if uri:
        return f'<img class="feature-icon-img" src="{uri}" alt="">'
    return f'<span>{fallback}</span>'


def get_agent(backend: str, model: str, temperature: float):
    """按界面配置创建或复用智能体。"""
    signature = (backend, model, round(temperature, 2))
    cached = st.session_state.get("agent_signature")
    if cached == signature and st.session_state.get("agent") is not None:
        return st.session_state.agent

    registry = build_default_registry()
    config = AgentConfig(
        backend=backend,
        model=model,
        temperature=round(temperature, 2),
    )
    agent = build_agent(backend=backend, config=config, registry=registry)
    st.session_state.agent = agent
    st.session_state.agent_signature = signature
    return agent


def parse_sources(tool_log):
    """从 search_labor_law 的调用日志中提取去重后的引用条文。"""
    sources = {}
    for item in tool_log:
        if item.get("name") != "search_labor_law" or not item.get("ok"):
            continue
        try:
            payload = json.loads(item.get("result", "{}"))
        except json.JSONDecodeError:
            continue
        for doc in payload.get("results", []):
            sources[doc.get("id") or doc.get("source")] = doc
    return list(sources.values())


def _doc_field(doc, key: str, default=None):
    """引用卡片同时兼容检索结果字典和 KnowledgeBase 的 Document 对象。"""
    if isinstance(doc, dict):
        return doc.get(key, default)
    return getattr(doc, key, default)


def source_card_html(doc) -> str:
    law = html.escape(str(_doc_field(doc, "law", "") or ""))
    article = html.escape(str(_doc_field(doc, "article", "") or ""))
    title = html.escape(str(_doc_field(doc, "title", "") or ""))
    text = html.escape(str(_doc_field(doc, "text", "") or ""))
    category = html.escape(str(_doc_field(doc, "category", "") or ""))
    score = _doc_field(doc, "score")
    score_html = (
        f'<span class="source-score">匹配度 {score:.1f}</span>'
        if isinstance(score, (int, float)) else ""
    )
    category_html = (
        f'<span class="source-category">{category}</span>' if category else ""
    )
    return f"""
    <div class="source-card">
      <div class="source-head">
        <span class="source-law">{law}</span>
        <span class="source-article">{article}</span>
        {score_html}
      </div>
      <div class="source-title">{title}{category_html}</div>
      <div class="source-text">{text}</div>
    </div>
    """


def render_sources(sources):
    if not sources:
        return
    chips = []
    for doc in sources[:6]:
        law = html.escape(str(_doc_field(doc, "law", "") or ""))
        article = html.escape(str(_doc_field(doc, "article", "") or ""))
        chips.append(f'<span class="citation-chip">{law} {article}</span>')
    if len(sources) > 6:
        chips.append(f'<span class="citation-chip">另有 {len(sources) - 6} 条</span>')
    st.markdown(
        '<div class="citation-strip"><span class="citation-label">本次引用</span>'
        + "".join(chips) + "</div>",
        unsafe_allow_html=True,
    )
    with st.expander(f"查看引用原文（{len(sources)} 条）", expanded=False):
        for doc in sources:
            st.markdown(source_card_html(doc), unsafe_allow_html=True)


def render_tool_trace(tool_log):
    if not tool_log:
        return
    success = sum(1 for item in tool_log if item.get("ok"))
    with st.expander(
        f"工具调用轨迹（{len(tool_log)} 次 · 成功 {success} 次）",
        expanded=False,
    ):
        for item in tool_log:
            ok = bool(item.get("ok"))
            with st.container(border=True):
                st.markdown(
                    f'<div class="trace-head">'
                    f'<span class="trace-dot {"ok" if ok else "fail"}"></span>'
                    f'<b>{html.escape(str(item.get("name", "")))}</b>'
                    f'<span class="trace-time">{html.escape(str(item.get("time", "")))}</span>'
                    f'<span class="trace-status {"ok" if ok else "fail"}">'
                    f'{"成功" if ok else "失败"}</span></div>',
                    unsafe_allow_html=True,
                )
                st.caption("调用参数")
                st.json(item.get("args", {}), expanded=False)
                st.caption("返回结果（截断）")
                result = str(item.get("result", ""))
                st.code(
                    result[:1200] + ("..." if len(result) > 1200 else ""),
                    language="json",
                )


def render_answer_meta(message):
    sources = message.get("sources", [])
    tools = message.get("tool_calls", [])
    badges = ['<span class="answer-badge">基于知识库</span>']
    if sources:
        badges.append(f'<span class="answer-badge">引用 {len(sources)} 条</span>')
    if tools:
        badges.append(f'<span class="answer-badge">工具 {len(tools)} 次</span>')
    st.markdown(
        f'<div class="answer-meta">{"".join(badges)}</div>',
        unsafe_allow_html=True,
    )


def render_assistant_meta(message):
    render_sources(message.get("sources", []))
    render_tool_trace(message.get("tool_calls", []))


def render_examples(prefix: str):
    columns = st.columns(2)
    for index, question in enumerate(EXAMPLE_QUESTIONS):
        with columns[index % 2]:
            if st.button(
                question,
                key=f"{prefix}_{index}",
                use_container_width=True,
            ):
                st.session_state.pending_prompt = question
                st.rerun()


def hero_html(kb) -> str:
    art = asset_img("hero.png", "hero-art", "劳动法问答示意插画")
    if not art:
        art = f"""
        <div class="hero-art-fallback">
          <div class="art-card art-card-a"><span>法规检索</span><b>{kb["total_articles"]} 条条文</b></div>
          <div class="art-card art-card-b"><span>金额测算</span><b>N / N+1 / 2N</b></div>
          <div class="art-card art-card-c"><span>引用核对</span><b>第 X 条原文</b></div>
        </div>
        """
    logo = asset_img("logo.png", "hero-logo", "劳法智答 Logo")
    if not logo:
        logo = '<span class="hero-logo-fallback">劳</span>'
    return f"""
    <div class="hero">
      <div>
        <div class="hero-kicker">{logo}<span>ModelScope-Agent · RAG · 可核对引用</span></div>
        <div class="hero-title">劳法智答<span>Labor Law Agent</span></div>
        <div class="hero-sub">
          把「找条文」和「算金额」交给工具，让每个法律结论都有出处。
          检索不到依据时，明确说不知道，而不是编造。
        </div>
        <div class="hero-pills">
          <span class="hero-pill">先检索，后回答</span>
          <span class="hero-pill">金额由工具计算</span>
          <span class="hero-pill">引用原文可核对</span>
        </div>
        <div class="hero-stats">
          <div class="hero-stat"><b>{kb["total_articles"]}</b><span>法规条文</span></div>
          <div class="hero-stat"><b>{len(kb["laws"])}</b><span>覆盖法规</span></div>
          <div class="hero-stat"><b>4</b><span>可调用工具</span></div>
        </div>
      </div>
      <div class="hero-art-wrap">{art}</div>
    </div>
    """


def sidebar_brand_html() -> str:
    logo = asset_img("logo.png", "sidebar-logo", "劳法智答 Logo")
    if not logo:
        logo = '<span class="sidebar-mark">劳</span>'
    return f"""
    <div class="sidebar-brand">
      {logo}
      <div>
        <div class="sidebar-name">劳法智答</div>
        <div class="sidebar-sub">Labor Law Agent · v1.0</div>
      </div>
    </div>
    """


def empty_state_html() -> str:
    art = asset_img("empty_state.png", "empty-art", "开始提问插画")
    if not art:
        art = """
        <div class="empty-art-fallback">
          <span>?</span>
          <b>输入一个劳动法问题</b>
          <small>例如：试用期最长可以约定多久？</small>
        </div>
        """
    return f"""
    <div class="empty-state">
      <div>
        <div class="empty-kicker">开始提问</div>
        <h2>先描述事实，再问结论</h2>
        <p>
          说清工作年限、月工资、解除方式和所在城市，回答会更准确。
          涉及金额时，系统会调用确定性工具计算，并展示引用的条文原文。
        </p>
      </div>
      <div class="empty-visual">{art}</div>
    </div>
    """


def feature_cards_html() -> str:
    items = [
        ("icon-search.png", "§", "法规检索",
         "用口语问题检索本地精选条文，返回法律名称、条号与原文。"),
        ("icon-calc.png", "N", "金额测算",
         "经济补偿、赔偿金、加班费由确定性工具计算，不让模型心算。"),
        ("icon-cite.png", "✓", "引用核对",
         "回答标注出处，前端展示原文与匹配度，可逐条核对。"),
    ]
    cards = "".join(
        f'<div class="feature-card">'
        f'<div class="feature-icon">{feature_icon(name, fallback)}</div>'
        f'<h3>{title}</h3><p>{desc}</p></div>'
        for name, fallback, title, desc in items
    )
    return f'<div class="feature-grid">{cards}</div>'


def steps_html() -> str:
    steps = [
        ("01", "提问", "用自然语言描述事实与诉求。"),
        ("02", "检索", "调用 search_labor_law，BM25 召回相关条文。"),
        ("03", "计算", "涉及金额时调用补偿或加班费工具。"),
        ("04", "回答", "模型只基于工具结果组织语言，并标注出处。"),
    ]
    cards = "".join(
        f'<div class="step"><b>{number}</b><h3>{title}</h3><p>{desc}</p></div>'
        for number, title, desc in steps
    )
    return f'<div class="steps">{cards}</div>'


# ---------------------------------------------------------------- 页首
kb = overview()
st.markdown(
    '<div class="notice">本系统提供一般性劳动法信息与测算辅助，'
    "不构成正式法律意见。具体案件请咨询专业律师或当地劳动保障部门。</div>",
    unsafe_allow_html=True,
)
st.markdown(hero_html(kb), unsafe_allow_html=True)

# ---------------------------------------------------------------- 侧边栏
with st.sidebar:
    st.markdown(sidebar_brand_html(), unsafe_allow_html=True)
    st.markdown('<div class="sidebar-label">页面背景</div>', unsafe_allow_html=True)
    st.segmented_control(
        "页面背景",
        options=list(THEME_OPTIONS.keys()),
        default="浅色",
        required=True,
        key="theme_choice",
        label_visibility="collapsed",
    )
    st.divider()
    st.markdown('<div class="sidebar-label">运行配置</div>', unsafe_allow_html=True)
    backend_label = st.selectbox(
        "智能体后端",
        list(BACKEND_OPTIONS.keys()),
        index=DEFAULT_BACKEND_INDEX,
        help=(
            "ms_agent：ModelScope-Agent 框架，项目主实现；"
            "openai_compat：DashScope 兼容端点 + 自管工具循环，用于排障对比。"
        ),
    )
    backend = BACKEND_OPTIONS[backend_label]
    model = st.text_input("模型名称", value=os.getenv("MODEL_NAME", "qwen-max"))
    temperature = st.slider(
        "生成温度", min_value=0.0, max_value=0.6, value=0.2, step=0.05,
        help="法律问答建议使用较低温度，减少随机发挥。",
    )

    st.divider()
    key_configured = not AgentConfig().missing_key()
    if key_configured:
        st.markdown(
            '<div class="status-card"><span class="status-dot"></span>'
            "API Key 已配置（从 .env 读取）</div>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="status-card warn"><span class="status-dot"></span>'
            "未检测到 DASHSCOPE_API_KEY</div>",
            unsafe_allow_html=True,
        )
        st.caption(
            "打开项目目录下的 .env，把 DASHSCOPE_API_KEY 改成你的百炼 API Key "
            "后重启应用。界面不会显示 Key 内容。"
        )

    st.divider()
    metric_left, metric_right = st.columns(2)
    metric_left.metric("条文", kb["total_articles"])
    metric_right.metric("法规", len(kb["laws"]))
    st.caption(
        "工具：search_labor_law / calculate_severance / "
        "calculate_overtime_pay / list_law_topics"
    )

    st.divider()
    if st.button("清空对话", use_container_width=True):
        st.session_state.messages = []
        st.session_state.pop("agent", None)
        st.session_state.pop("agent_signature", None)
        st.rerun()

    st.caption("演示提示：先问法规，再问金额，最后故意问一个知识库外的问题。")

# ---------------------------------------------------------------- 页签
tab_chat, tab_knowledge, tab_about = st.tabs(
    ["智能问答", "知识库浏览", "使用说明"]
)

# ---------------------------------------------------------------- 智能问答
with tab_chat:
    if "messages" not in st.session_state:
        st.session_state.messages = []

    messages = st.session_state.messages

    intro_container = None
    if not messages:
        intro_container = st.container()
        with intro_container:
            st.markdown(empty_state_html(), unsafe_allow_html=True)
            st.markdown('<div class="example-label">试试这些问题</div>',
                        unsafe_allow_html=True)
            render_examples("empty")
    else:
        with st.expander("换个问题试试", expanded=False):
            render_examples("more")

    for message in messages:
        avatar = assistant_avatar() if message["role"] == "assistant" else None
        with st.chat_message(message["role"], avatar=avatar):
            if message["role"] == "assistant":
                render_answer_meta(message)
            st.markdown(message["content"])
            if message["role"] == "assistant":
                render_assistant_meta(message)

    pending = st.session_state.pop("pending_prompt", None)
    prompt = st.chat_input("输入你的劳动法问题，例如：被违法辞退能拿多少赔偿？")
    prompt = prompt or pending

    if prompt:
        if not key_configured:
            st.error(
                "尚未配置有效的 DASHSCOPE_API_KEY。请打开 .env 填入你的百炼 "
                "API Key 后重启应用。"
            )
        else:
            if intro_container is not None:
                intro_container.empty()
            st.session_state.messages.append(
                {"role": "user", "content": prompt}
            )
            with st.chat_message("user"):
                st.markdown(prompt)

            with st.chat_message("assistant", avatar=assistant_avatar()):
                try:
                    agent = get_agent(backend, model, temperature)
                    agent.registry.clear_log()
                    history = [
                        {"role": item["role"], "content": item["content"]}
                        for item in st.session_state.messages[:-1]
                    ]
                    with st.spinner("正在检索法规并生成回答..."):
                        answer = agent.chat(prompt, history=history)
                    tool_log = list(agent.registry.call_log)
                    sources = parse_sources(tool_log)
                    render_answer_meta({
                        "sources": sources,
                        "tool_calls": tool_log,
                    })
                    st.markdown(answer)
                    render_sources(sources)
                    render_tool_trace(tool_log)
                except AgentError as exc:
                    st.error(f"运行失败：{exc}")
                except Exception as exc:  # noqa: BLE001
                    st.error(f"意外错误：{exc}")
                else:
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": answer,
                        "sources": sources,
                        "tool_calls": tool_log,
                    })
                    st.rerun()

# ---------------------------------------------------------------- 知识库
with tab_knowledge:
    data = overview()
    columns = st.columns(3)
    columns[0].metric("法规条文", data["total_articles"])
    columns[1].metric("覆盖法规", len(data["laws"]))
    columns[2].metric("工具数量", len(build_default_registry().names()))

    filter_left, filter_right = st.columns([1.35, 1])
    with filter_left:
        keyword = st.text_input(
            "在知识库中搜索",
            placeholder="输入关键词，如：试用期、经济补偿、加班",
        )
    with filter_right:
        law_names = ["全部法规"] + [item["law"] for item in data["laws"]]
        selected_law = st.selectbox("按法规筛选", law_names)

    documents = get_documents()
    if keyword:
        lowered = keyword.lower()
        documents = [
            doc for doc in documents
            if lowered in (doc.title + doc.text + " ".join(doc.keywords)).lower()
        ]
    if selected_law != "全部法规":
        documents = [doc for doc in documents if doc.law == selected_law]

    with st.expander("检索调试：看看 BM25 会召回什么", expanded=False):
        query = st.text_input(
            "输入一个自然语言问题",
            key="retrieval_debug",
            placeholder="例如：被辞退能拿多少补偿",
        )
        if query:
            results = get_retriever().search(query, top_k=5)
            if not results:
                st.info("没有召回结果，说明该问题可能超出当前知识库范围。")
            else:
                for doc in results:
                    st.markdown(source_card_html(doc), unsafe_allow_html=True)

    st.caption(f"当前筛选结果：{len(documents)} 条")
    grouped = {}
    for doc in documents:
        grouped.setdefault(doc.law, []).append(doc)

    if not documents:
        st.info("没有匹配的条文，换个关键词或法规试试。")
    for law, docs in grouped.items():
        with st.expander(f"{law}（{len(docs)} 条）", expanded=False):
            for doc in docs:
                st.markdown(source_card_html(doc), unsafe_allow_html=True)

# ---------------------------------------------------------------- 使用说明
with tab_about:
    st.markdown('<div class="section-heading">系统做什么</div>',
                unsafe_allow_html=True)
    st.markdown(
        "本系统把「劳动法条文检索」与「金额测算」封装成工具，交给 "
        "ModelScope-Agent 的 LLMAgent 编排：模型先检索本地知识库，再基于"
        "条文回答，需要算钱时调用计算工具。检索不到依据时，系统会明确拒答，"
        "而不是让模型编造。"
    )
    st.markdown(feature_cards_html(), unsafe_allow_html=True)

    st.markdown('<div class="section-heading">从提问到引用，四步完成</div>',
                unsafe_allow_html=True)
    st.markdown(steps_html(), unsafe_allow_html=True)

    st.markdown('<div class="section-heading">能力边界</div>',
                unsafe_allow_html=True)
    st.markdown(
        """
        <div class="boundary-grid">
          <div class="boundary-card do">
            <h3>可以做什么</h3>
            <ul>
              <li>检索劳动合同、工时、年休假、社保等常见条文</li>
              <li>测算经济补偿 N、代通知金 +1、违法解除 2N</li>
              <li>按 21.75 天 / 8 小时折算工作日、休息日、节假日加班费</li>
              <li>展示引用原文与工具调用轨迹，方便逐条核对</li>
            </ul>
          </div>
          <div class="boundary-card dont">
            <h3>不做什么</h3>
            <ul>
              <li>不替代律师出具正式法律意见</li>
              <li>不判断证据真实性、事实认定与诉讼策略</li>
              <li>不覆盖地方法规、司法解释与全部判例</li>
              <li>不在知识库无依据时硬答或编造条文</li>
            </ul>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="section-heading">技术栈</div>',
                unsafe_allow_html=True)
    st.markdown(
        """
        <div class="tech-row">
          <span class="tech-pill">ModelScope-Agent / LLMAgent</span>
          <span class="tech-pill">DashScope OpenAI 兼容端点</span>
          <span class="tech-pill">纯 Python BM25</span>
          <span class="tech-pill">Streamlit</span>
          <span class="tech-pill">pytest</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("二次开发：新增法规 / 新增工具 / 切换后端", expanded=False):
        st.markdown(
            "新增法规：编辑 `knowledge_base/data/labor_law.json`，重启即可重建索引。\n\n"
            "新增工具：在 `tools/legal_tools.py` 写函数，再在 "
            "`tools/__init__.py` 的 `build_default_registry()` 中注册。\n\n"
            "切换后端：侧边栏直接切换，业务代码不变。"
        )

    st.caption(DISCLAIMER)

st.markdown(
    '<div class="footer">劳法智答 · 大模型应用开发期末大作业 · '
    "ModelScope-Agent + DashScope + Streamlit</div>",
    unsafe_allow_html=True,
)
