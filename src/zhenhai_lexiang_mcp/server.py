"""MCP stdio entry point."""

from __future__ import annotations

from typing import Any, Callable

from mcp.server.fastmcp import FastMCP

from .client import LexiangError
from .settings import ConfigurationError
from .tools import get_kb_entry as read_entry
from .tools import list_kb_tree as read_tree
from .tools import rag_search as search


mcp = FastMCP("zhenhai-lexiang", instructions="腾讯乐享知识库只读工具。工具错误会返回中文补配说明。")


def _safe(call: Callable[..., dict[str, Any]], **kwargs: Any) -> dict[str, Any]:
    try:
        return {"ok": True, "data": call(**kwargs)}
    except (ConfigurationError, LexiangError) as exc:
        return {"ok": False, "error": str(exc)}
    except Exception:
        return {"ok": False, "error": "乐享工具发生未预期错误；请运行 `lexiang-mcp doctor` 后重试。"}


@mcp.tool()
def list_kb_tree(space_id: str = "", parent_id: str = "", depth: int = 1, max_items: int = 100) -> dict[str, Any]:
    """读取乐享知识库目录结构。parent_id 留空表示根目录。"""
    return _safe(read_tree, space_id=space_id, parent_id=parent_id, depth=depth, max_items=max_items)


@mcp.tool()
def rag_search(query: str, space_id: str = "", entry_id: str = "", team_id: str = "", top_n: int = 5) -> dict[str, Any]:
    """根据问题或关键词检索乐享知识库，AI 搜索不可用时自动回退关键词搜索。"""
    return _safe(search, query=query, space_id=space_id, entry_id=entry_id, team_id=team_id, top_n=top_n)


@mcp.tool()
def get_kb_entry(entry_id: str, include_content: bool = True) -> dict[str, Any]:
    """读取指定乐享知识条目的元数据和可直接获取的正文。"""
    return _safe(read_entry, entry_id=entry_id, include_content=include_content)


def run() -> None:
    mcp.run(transport="stdio")
