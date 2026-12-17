"""智能体配置、双后端与 ms-agent 工具适配器测试。

这些测试不需要真实 API Key：只验证构造、配置转换、错误提示与工具
服务适配，不发起模型请求。
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from agents.core import AgentConfig, AgentError, build_agent
from agents.prompts import SYSTEM_PROMPT
from tools import build_default_registry


def _no_key_config(**overrides) -> AgentConfig:
    config = AgentConfig(api_key="", **overrides)
    return config


def test_agent_config_detects_missing_key():
    assert _no_key_config().missing_key() is True
    assert AgentConfig(api_key="在这里填你的_API_Key").missing_key() is True
    assert AgentConfig(api_key="<DASHSCOPE_API_KEY>").missing_key() is True
    assert AgentConfig(api_key="sk-test").missing_key() is False


def test_unknown_backend_raises():
    with pytest.raises(AgentError):
        build_agent(backend="no_such_backend", config=_no_key_config())


def test_openai_compat_agent_reports_missing_key_on_chat():
    agent = build_agent(backend="openai_compat", config=_no_key_config())
    assert agent.available_tools()
    with pytest.raises(AgentError, match="DASHSCOPE_API_KEY"):
        agent.chat("你好")


def test_ms_agent_reports_missing_key_on_chat():
    agent = build_agent(backend="ms_agent", config=_no_key_config())
    assert "search_labor_law" in agent.available_tools()
    with pytest.raises(AgentError, match="DASHSCOPE_API_KEY"):
        agent.chat("你好")


def test_openai_compat_tool_schemas_are_complete():
    agent = build_agent(backend="openai_compat", config=_no_key_config())
    schemas = agent._tool_schemas()
    names = {item["function"]["name"] for item in schemas}
    assert names == {
        "search_labor_law",
        "calculate_severance",
        "calculate_overtime_pay",
        "list_law_topics",
    }
    for item in schemas:
        assert item["function"]["description"]
        assert item["function"]["parameters"]["type"] == "object"


def test_system_prompt_enforces_retrieval_and_refusal():
    assert "search_labor_law" in SYSTEM_PROMPT
    assert "不得编造" in SYSTEM_PROMPT
    assert "未收录" in SYSTEM_PROMPT
    assert "2N" in SYSTEM_PROMPT


def test_trim_history_limits_and_filters():
    from agents.core import _trim_history

    history = [
        {"role": "system", "content": "ignored"},
        {"role": "user", "content": "q1"},
        {"role": "assistant", "content": "a1"},
        {"role": "user", "content": "q2"},
        {"role": "assistant", "content": "a2"},
    ]
    trimmed = _trim_history(history, 3)
    assert [item["content"] for item in trimmed] == ["a1", "q2", "a2"]


def test_ms_agent_tool_server_lists_and_calls_tools():
    pytest.importorskip("ms_agent")
    from tools.ms_agent_adapter import LocalLawToolServer

    registry = build_default_registry()
    server = LocalLawToolServer(SimpleNamespace(output_dir="."), registry)
    tools = asyncio.run(server.get_tools())
    assert "labor_law" in tools
    names = {item["tool_name"] for item in tools["labor_law"]}
    assert "search_labor_law" in names

    raw = asyncio.run(server.call_tool(
        "labor_law",
        tool_name="list_law_topics",
        tool_args={},
    ))
    payload = json.loads(raw)
    assert payload["total_articles"] >= 20


def test_ms_agent_config_builds_with_dummy_key(tmp_path):
    """ms-agent 安装时，配置应能被正确加载并覆盖为 DashScope。"""
    pytest.importorskip("ms_agent")
    from agents.core import MsAgentAgent

    config = AgentConfig(
        api_key="sk-test",
        agent_config_path=str(
            Path(__file__).resolve().parent.parent / "agents" / "agent.yaml"
        ),
    )
    agent = MsAgentAgent(config=config)
    built = agent._build_config()
    assert built.llm.service == "dashscope"
    assert built.llm.model == config.model
    assert built.llm.dashscope_api_key == "sk-test"
    assert built.generation_config.stream is False
    assert "劳法智答" in built.prompt.system
