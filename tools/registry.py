"""工具注册表。

把普通 Python 函数包装成智能体可调用的工具，并统一成 OpenAI function
calling 的 JSON Schema。每次调用都会记录到 ``call_log``，供前端展示
「智能体到底调用了什么」——这既是可解释性，也是答辩时的演示材料。
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional


class ToolError(RuntimeError):
    """工具执行失败（参数不对、知识库缺失等）。"""


class Tool:
    """一个可被智能体调用的工具。"""

    def __init__(self, func: Callable[[Dict[str, Any]], Any], name: str,
                 description: str, parameters: Dict[str, Any]) -> None:
        self.func = func
        self.name = name
        self.description = description
        self.parameters = parameters

    def __call__(self, args: Dict[str, Any]) -> Any:
        try:
            return self.func(args)
        except ToolError:
            raise
        except Exception as exc:  # 工具内部异常不应让整个智能体崩溃
            raise ToolError(f"工具 {self.name} 执行失败：{exc}") from exc

    def to_schema(self) -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class ToolRegistry:
    """工具注册表与调用日志。"""

    def __init__(self) -> None:
        self._tools: Dict[str, Tool] = {}
        self.call_log: List[Dict[str, Any]] = []

    def register(self, func: Callable[[Dict[str, Any]], Any],
                 name: Optional[str] = None,
                 description: Optional[str] = None,
                 parameters: Optional[Dict[str, Any]] = None) -> Callable:
        tool = Tool(
            func=func,
            name=name or func.__name__,
            description=description or (func.__doc__ or "").strip(),
            parameters=parameters or {"type": "object", "properties": {}},
        )
        self._tools[tool.name] = tool
        return func

    def get(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)

    def all(self) -> List[Tool]:
        return list(self._tools.values())

    def names(self) -> List[str]:
        return list(self._tools.keys())

    def clear_log(self) -> None:
        self.call_log.clear()

    def call(self, name: str, args: Optional[Dict[str, Any]] = None) -> str:
        """调用工具，返回给模型看的文本。"""
        args = args or {}
        tool = self._tools.get(name)
        if tool is None:
            result = json.dumps(
                {"error": f"工具 {name} 不存在", "available": self.names()},
                ensure_ascii=False,
            )
            self._log(name, args, result, ok=False)
            return result
        try:
            output = tool(args)
        except ToolError as exc:
            result = json.dumps({"error": str(exc)}, ensure_ascii=False)
            self._log(name, args, result, ok=False)
            return result

        if isinstance(output, str):
            result = output
        else:
            result = json.dumps(output, ensure_ascii=False, default=str)
        self._log(name, args, result, ok=True)
        return result

    def _log(self, name: str, args: Dict[str, Any], result: str,
             ok: bool) -> None:
        self.call_log.append({
            "time": datetime.now().strftime("%H:%M:%S"),
            "name": name,
            "args": args,
            "ok": ok,
            "result": result,
        })
