"""ModelScope-Agent（ms-agent）工具适配器。

ms-agent 的 ``ToolManager`` 只识别 ``ToolBase`` 子类或 MCP 服务，不能直接
注册普通 Python 函数。本模块把项目统一的 ``ToolRegistry`` 包装成一个
本地工具服务，使同一套业务工具既能被 ms-agent 调用，也能被 OpenAI
兼容后端的 function calling 调用。
"""

from __future__ import annotations

from typing import Any, Dict

from .registry import ToolRegistry

try:  # pragma: no cover - ms-agent 未安装时仍可导入其他模块
    from ms_agent.tools.base import ToolBase
    from ms_agent.llm.utils import Tool
except ImportError:  # pragma: no cover
    ToolBase = object  # type: ignore[assignment,misc]
    Tool = dict  # type: ignore[assignment,misc]


class LocalLawToolServer(ToolBase):
    """把 ``ToolRegistry`` 暴露为 ms-agent 的本地工具服务。

    ToolManager 会把服务名与工具名拼接成 ``labor_law---search_labor_law``，
    模型看到的是拼接后的完整名称；调用时会去掉前缀，回到这里执行。
    """

    SERVER_NAME = "labor_law"

    def __init__(self, config: Any, registry: ToolRegistry) -> None:
        super().__init__(config)
        self.registry = registry

    async def connect(self) -> None:
        return None

    async def _get_tools_inner(self) -> Dict[str, Any]:
        tools = []
        for tool in self.registry.all():
            tools.append(
                Tool(
                    tool_name=tool.name,
                    server_name=self.SERVER_NAME,
                    description=tool.description,
                    parameters=tool.parameters,
                )
            )
        return {self.SERVER_NAME: tools}

    async def call_tool(self, server_name: str, *, tool_name: str,
                        tool_args: dict) -> str:
        return self.registry.call(tool_name, tool_args or {})
