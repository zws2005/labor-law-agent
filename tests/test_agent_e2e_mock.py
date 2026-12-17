"""端到端测试：本地模拟 OpenAI 兼容接口，验证两个后端的工具调用闭环。

不访问外网、不需要真实 API Key。模拟服务第一次返回 tool_calls 要求检索
法规，第二次根据 tool 消息返回最终回答。这样可以在提交前验证
「智能体 -> 工具 -> 模型 -> 最终回答」链路是否真的接通。
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from agents.core import AgentConfig, build_agent
from tools import build_default_registry


class _MockHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        messages = body.get("messages", [])
        tools = body.get("tools") or []
        tool_message = next(
            (item for item in messages if item.get("role") == "tool"), None
        )

        if tool_message is None:
            tool_name = next(
                (item["function"]["name"] for item in tools
                 if "search_labor_law" in item["function"]["name"]),
                "search_labor_law",
            )
            message = {
                "role": "assistant",
                "content": None,
                "tool_calls": [{
                    "id": "call_1",
                    "type": "function",
                    "function": {
                        "name": tool_name,
                        "arguments": json.dumps(
                            {"query": "经济补偿怎么算", "top_k": 2},
                            ensure_ascii=False,
                        ),
                    },
                }],
            }
            finish_reason = "tool_calls"
        else:
            message = {
                "role": "assistant",
                "content": (
                    "根据《中华人民共和国劳动合同法》第四十七条，经济补偿按"
                    "劳动者在本单位工作的年限，每满一年支付一个月工资。\n\n"
                    "以上为一般性信息，不构成正式法律意见。"
                ),
            }
            finish_reason = "stop"

        payload = {
            "id": "chatcmpl-mock",
            "object": "chat.completion",
            "created": 0,
            "model": body.get("model", "mock-model"),
            "choices": [{
                "index": 0,
                "message": message,
                "finish_reason": finish_reason,
            }],
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 10,
                "total_tokens": 20,
            },
        }
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args) -> None:
        return None


@pytest.fixture(scope="module")
def mock_base_url():
    server = HTTPServer(("127.0.0.1", 0), _MockHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1"
    finally:
        server.shutdown()
        thread.join(timeout=5)


def _config(base_url: str) -> AgentConfig:
    return AgentConfig(
        api_key="sk-test",
        base_url=base_url,
        model="qwen-max",
        temperature=0.0,
    )


def test_openai_compat_end_to_end_with_mock(mock_base_url):
    registry = build_default_registry()
    agent = build_agent(
        backend="openai_compat",
        config=_config(mock_base_url),
        registry=registry,
    )
    answer = agent.chat("经济补偿怎么算？")
    assert "第四十七条" in answer
    assert registry.call_log
    assert registry.call_log[0]["name"] == "search_labor_law"
    assert registry.call_log[0]["ok"] is True


def test_ms_agent_end_to_end_with_mock(mock_base_url):
    pytest.importorskip("ms_agent")
    registry = build_default_registry()
    agent = build_agent(
        backend="ms_agent",
        config=_config(mock_base_url),
        registry=registry,
    )
    answer = agent.chat("经济补偿怎么算？")
    assert "第四十七条" in answer
    assert any(
        item["name"] == "search_labor_law" and item["ok"]
        for item in registry.call_log
    )
