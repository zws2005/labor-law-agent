"""智能体核心：双后端实现。

- ``MsAgentAgent``：基于 ModelScope-Agent（ms-agent 1.x）的 ``LLMAgent``，
  通过 ``ToolBase`` 适配器注册本地法规工具。项目默认后端。
- ``OpenAICompatAgent``：基于 DashScope 的 OpenAI 兼容端点，自管 function
  calling 循环。作为不依赖 ms-agent 的备用实现，便于排障与对比演示。

两个实现共享同一套工具、提示词与会话接口，切换后端不改业务代码。
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from agents.prompts import SYSTEM_PROMPT
from tools import ToolRegistry, build_default_registry

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"


def load_dotenv() -> None:
    """极简 .env 加载，避免强依赖 python-dotenv。"""
    path = PROJECT_ROOT / ".env"
    if not path.exists():
        return
    with path.open(encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)


@dataclass
class AgentConfig:
    """智能体配置。全部来自环境变量，不硬编码任何密钥。"""

    backend: str = field(
        default_factory=lambda: os.getenv("AGENT_BACKEND", "ms_agent")
    )
    model: str = field(default_factory=lambda: os.getenv("MODEL_NAME", "qwen-max"))
    api_key: str = field(
        default_factory=lambda: os.getenv("DASHSCOPE_API_KEY", "")
    )
    base_url: str = field(
        default_factory=lambda: os.getenv("DASHSCOPE_BASE_URL", DEFAULT_BASE_URL)
    )
    temperature: float = field(
        default_factory=lambda: float(os.getenv("TEMPERATURE", "0.2"))
    )
    max_tool_rounds: int = field(
        default_factory=lambda: int(os.getenv("MAX_TOOL_ROUNDS", "6"))
    )
    max_history_messages: int = field(
        default_factory=lambda: int(os.getenv("MAX_HISTORY_MESSAGES", "12"))
    )
    system_prompt: str = field(default_factory=lambda: SYSTEM_PROMPT)
    agent_config_path: str = field(
        default_factory=lambda: os.getenv(
            "MS_AGENT_CONFIG", str(PROJECT_ROOT / "agents" / "agent.yaml")
        )
    )

    def missing_key(self) -> bool:
        key = self.api_key.strip()
        if not key:
            return True
        lowered = key.lower()
        placeholders = (
            "在这里填", "你的百炼", "你的_api_key",
            "<dashscope_api_key>", "your_api_key", "your-api-key",
        )
        return any(marker in lowered for marker in placeholders)


class AgentError(RuntimeError):
    """智能体运行期错误（缺 Key、接口失败、框架异常等）。"""


class BaseAgent(ABC):
    """智能体统一接口。前端只依赖这四个方法/属性。"""

    name: str = "base"

    def __init__(self, config: AgentConfig,
                 registry: Optional[ToolRegistry] = None) -> None:
        self.config = config
        self.registry = registry or build_default_registry()

    @abstractmethod
    def chat(self, message: str,
             history: Optional[List[Dict[str, str]]] = None) -> str:
        """多轮对话，返回最终文本。"""

    @abstractmethod
    def ask_with_tools(self, message: str) -> str:
        """带工具调用的一次完整问答。"""

    def available_tools(self) -> List[str]:
        return self.registry.names()


def _trim_history(history: Optional[List[Dict[str, str]]],
                  limit: int) -> List[Dict[str, str]]:
    history = history or []
    cleaned = [
        {"role": item["role"], "content": str(item.get("content", ""))}
        for item in history
        if item.get("role") in ("user", "assistant") and item.get("content")
    ]
    return cleaned[-limit:]


def _api_error_detail(exc: Exception) -> str:
    """提取 OpenAI 兼容接口返回的错误说明，便于定位配额或权限问题。"""
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        error = body.get("error")
        if not isinstance(error, dict):
            error = body
        return str(error.get("message") or error.get("code") or "")
    return ""


class OpenAICompatAgent(BaseAgent):
    """DashScope OpenAI 兼容端点 + 自管 function calling 循环。"""

    name = "openai_compat"

    def __init__(self, config: Optional[AgentConfig] = None,
                 registry: Optional[ToolRegistry] = None) -> None:
        load_dotenv()
        super().__init__(config or AgentConfig(), registry)
        self._client = None

    def _get_client(self):
        if self._client is None:
            if self.config.missing_key():
                raise AgentError(
                    "缺少有效 DASHSCOPE_API_KEY。请在项目目录 .env 中填入"
                    "阿里云百炼 API Key 后重启（不要保留占位符）。"
                )
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise AgentError(
                    "缺少依赖 openai，请执行 pip install -r requirements.txt"
                ) from exc
            self._client = OpenAI(
                api_key=self.config.api_key,
                base_url=self.config.base_url,
                timeout=60.0,
                max_retries=0,
            )
        return self._client

    def _tool_schemas(self) -> List[Dict[str, Any]]:
        return [tool.to_schema() for tool in self.registry.all()]

    def _completion(self, messages: List[Dict[str, Any]],
                    tools: List[Dict[str, Any]]):
        client = self._get_client()
        last_error: Optional[Exception] = None
        for attempt in range(3):
            try:
                return client.chat.completions.create(
                    model=self.config.model,
                    messages=messages,
                    tools=tools or None,
                    temperature=self.config.temperature,
                )
            except Exception as exc:  # noqa: BLE001 - 统一转换为友好错误
                last_error = exc
                status = getattr(exc, "status_code", None)
                detail = _api_error_detail(exc)
                if status == 401:
                    raise AgentError(
                        "API Key 无效，请检查 .env 中的 DASHSCOPE_API_KEY。"
                    ) from exc
                if status == 403:
                    if "Free quota exhausted" in detail or "AllocationQuota" in detail:
                        raise AgentError(
                            "百炼账户的免费额度已用完。请在百炼控制台充值，"
                            "或关闭「仅使用免费额度」模式，或更换仍有额度的模型后重试。"
                        ) from exc
                    raise AgentError(
                        f"接口拒绝访问（403）："
                        f"{detail or '请检查账号权限与模型开通情况'}"
                    ) from exc
                if status == 404:
                    raise AgentError(
                        f"模型 {self.config.model} 不存在或未开通，"
                        "请检查 .env 中的 MODEL_NAME。"
                    ) from exc
                if attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
        raise AgentError(f"模型接口调用失败：{last_error}") from last_error

    def chat(self, message: str,
             history: Optional[List[Dict[str, str]]] = None) -> str:
        message = (message or "").strip()
        if not message:
            raise AgentError("输入不能为空，请输入你的问题。")

        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": self.config.system_prompt},
        ]
        messages.extend(_trim_history(history, self.config.max_history_messages))
        messages.append({"role": "user", "content": message})
        tools = self._tool_schemas()

        for _ in range(self.config.max_tool_rounds):
            rsp = self._completion(messages, tools)
            choice = rsp.choices[0].message
            calls = getattr(choice, "tool_calls", None)
            if not calls:
                return choice.content or ""

            messages.append({
                "role": "assistant",
                "content": choice.content or "",
                "tool_calls": [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.function.name,
                            "arguments": call.function.arguments,
                        },
                    }
                    for call in calls
                ],
            })

            for call in calls:
                name = call.function.name
                try:
                    args = json.loads(call.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                result = self.registry.call(name, args)
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "name": name,
                    "content": result,
                })

        return (
            "已达到最大工具调用轮数。请把问题拆小一些，或提高 "
            "MAX_TOOL_ROUNDS 后重试。"
        )

    def ask_with_tools(self, message: str) -> str:
        return self.chat(message)


def _run_async(coro):
    """在同步代码中运行协程；若已在事件循环里，则换线程执行。"""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


class MsAgentAgent(BaseAgent):
    """基于 ModelScope-Agent（ms-agent 1.x）的 LLMAgent 实现。"""

    name = "ms_agent"

    def __init__(self, config: Optional[AgentConfig] = None,
                 registry: Optional[ToolRegistry] = None) -> None:
        load_dotenv()
        super().__init__(config or AgentConfig(), registry)

    def _ensure_ready(self) -> None:
        if self.config.missing_key():
            raise AgentError(
                "缺少有效 DASHSCOPE_API_KEY。请在项目目录 .env 中填入"
                "阿里云百炼 API Key 后重启（不要保留占位符）。"
            )
        try:
            import ms_agent  # noqa: F401
        except ImportError as exc:
            raise AgentError(
                "未安装 ms-agent。请执行 pip install -r requirements.txt，"
                "或在侧边栏切换为 openai_compat 后端。"
            ) from exc
        if not Path(self.config.agent_config_path).exists():
            raise AgentError(
                f"找不到 ms-agent 配置文件：{self.config.agent_config_path}"
            )

    def _build_config(self):
        from ms_agent.config.config import Config
        from omegaconf import OmegaConf

        config = Config.from_task(self.config.agent_config_path)
        OmegaConf.update(config, "llm.service", "dashscope", merge=True)
        OmegaConf.update(config, "llm.model", self.config.model, merge=True)
        OmegaConf.update(
            config, "llm.dashscope_api_key", self.config.api_key, merge=True
        )
        OmegaConf.update(
            config, "llm.dashscope_base_url", self.config.base_url, merge=True
        )
        OmegaConf.update(
            config, "generation_config.temperature",
            self.config.temperature, merge=True
        )
        OmegaConf.update(
            config, "generation_config.stream", False, merge=True
        )
        OmegaConf.update(
            config, "prompt.system", self.config.system_prompt, merge=True
        )
        OmegaConf.update(
            config, "max_chat_round", self.config.max_tool_rounds, merge=True
        )
        OmegaConf.update(
            config, "output_dir",
            str(PROJECT_ROOT / ".runtime" / "ms_agent"), merge=True
        )
        return config

    def _create_agent(self):
        from ms_agent import LLMAgent
        from ms_agent.tools import ToolManager
        from tools.ms_agent_adapter import LocalLawToolServer

        registry = self.registry
        config = self._build_config()

        class _LaborLawLLMAgent(LLMAgent):
            """在标准 ToolManager 上追加本地法规工具服务。"""

            async def prepare_tools(self) -> None:
                self.tool_manager = ToolManager(
                    self.config,
                    self.mcp_config,
                    self.mcp_client,
                    trust_remote_code=self.trust_remote_code,
                )
                self.tool_manager.register_tool(
                    LocalLawToolServer(self.config, registry)
                )
                await self.tool_manager.connect()

        return _LaborLawLLMAgent(config=config, tag="labor-law-agent")

    def _build_messages(self, message: str,
                        history: Optional[List[Dict[str, str]]]):
        from ms_agent.llm.utils import Message

        messages = [Message(role="system", content=self.config.system_prompt)]
        for item in _trim_history(history, self.config.max_history_messages):
            messages.append(
                Message(role=item["role"], content=item["content"])
            )
        messages.append(Message(role="user", content=message))
        return messages

    @staticmethod
    def _extract_answer(result: Any) -> str:
        if result is None:
            return ""
        messages = result if isinstance(result, list) else [result]
        for msg in reversed(messages):
            role = getattr(msg, "role", None)
            content = getattr(msg, "content", None)
            if role is None and isinstance(msg, dict):
                role = msg.get("role")
                content = msg.get("content")
            if role == "assistant" and content:
                if isinstance(content, list):
                    content = "".join(
                        part.get("text", "") if isinstance(part, dict) else str(part)
                        for part in content
                    )
                return str(content)
        return ""

    def chat(self, message: str,
             history: Optional[List[Dict[str, str]]] = None) -> str:
        message = (message or "").strip()
        if not message:
            raise AgentError("输入不能为空，请输入你的问题。")
        self._ensure_ready()

        try:
            agent = self._create_agent()
            messages = self._build_messages(message, history)
            result = _run_async(agent.run(messages, stream=False))
        except AgentError:
            raise
        except Exception as exc:  # noqa: BLE001 - 框架异常转为友好提示
            raise AgentError(
                f"ModelScope-Agent 运行失败：{exc}。"
                "可切换到 openai_compat 后端排查，或检查网络与 API 配额。"
            ) from exc

        answer = self._extract_answer(result)
        if not answer:
            raise AgentError(
                "ModelScope-Agent 未返回有效回答。请检查模型配置或切换后端重试。"
            )
        return answer

    def ask_with_tools(self, message: str) -> str:
        return self.chat(message)


def build_agent(backend: str = "",
                config: Optional[AgentConfig] = None,
                registry: Optional[ToolRegistry] = None) -> BaseAgent:
    """工厂函数：按名字创建智能体。"""
    config = config or AgentConfig()
    backend = (backend or config.backend or "ms_agent").strip().lower()
    if backend in ("openai_compat", "openai", "compat"):
        return OpenAICompatAgent(config=config, registry=registry)
    if backend in ("ms_agent", "modelscope", "msagent"):
        return MsAgentAgent(config=config, registry=registry)
    raise AgentError(
        f"未知 backend：{backend}（可选 ms_agent / openai_compat）"
    )
