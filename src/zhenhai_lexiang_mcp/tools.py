"""The three stable, read-only MCP tool implementations."""

from __future__ import annotations

from typing import Any

from .client import Entry, LexiangClient, LexiangError, _download_url


def list_kb_tree(*, space_id: str = "", parent_id: str = "", depth: int = 1, max_items: int = 100, client: LexiangClient | None = None) -> dict[str, Any]:
    api = client or LexiangClient()
    resolved_space = space_id or api.settings.default_space_id or _first_space(api)
    return {"space_id": resolved_space, "parent_id": parent_id, "entries": _tree(api, resolved_space, parent_id, min(max(depth, 1), 3), min(max(max_items, 1), 100))}


def rag_search(*, query: str, space_id: str = "", entry_id: str = "", team_id: str = "", top_n: int = 5, client: LexiangClient | None = None) -> dict[str, Any]:
    api = client or LexiangClient()
    targets = _targets(api, space_id=space_id, entry_id=entry_id, team_id=team_id)
    try:
        return {"mode": "ai_search", "targets": targets, "results": api.ai_search(query=query, targets=targets, top_n=top_n)}
    except LexiangError as exc:
        fallback_space = space_id or api.settings.default_space_id
        entries = api.search_entries(keyword=query, space_id=fallback_space, team_id=team_id, limit=top_n)
        return {"mode": "entry_search_fallback", "warning": str(exc), "targets": [{"type": "space", "id": fallback_space}] if fallback_space else [{"type": "team", "id": team_id or api.settings.team_id}], "results": [_entry_dict(entry) for entry in entries]}


def get_kb_entry(*, entry_id: str, include_content: bool = True, client: LexiangClient | None = None) -> dict[str, Any]:
    api = client or LexiangClient()
    detail = api.get_entry(entry_id)
    data = detail.get("data") or {}
    attrs = data.get("attributes") or {}
    result: dict[str, Any] = {"id": str(data.get("id") or entry_id), "name": str(attrs.get("name") or ""), "entry_type": str(attrs.get("entry_type") or ""), "created_at": str(attrs.get("created_at") or ""), "updated_at": str(attrs.get("updated_at") or ""), "has_children": bool(attrs.get("has_children")), "download_url": _download_url(detail)}
    if not include_content:
        return result
    if result["entry_type"] == "page":
        result.update({"content_type": "html", "content": api.get_page_content(entry_id)})
    elif result["download_url"] and _looks_like_text(result):
        try:
            result.update({"content_type": "text", "content": api.download_entry_text(entry_id)})
        except LexiangError as exc:
            result["content_error"] = str(exc)
    elif result["download_url"]:
        result["content_error"] = "该文件可下载，但不是可安全直接读取的文本格式。"
    else:
        result["content_error"] = "该知识节点没有可通过 API 直接读取的正文。"
    return result


def _first_space(api: LexiangClient) -> str:
    spaces = api.list_spaces(limit=1)
    if not spaces:
        raise LexiangError("没有读到可用乐享知识库。")
    return spaces[0]["id"]


def _targets(api: LexiangClient, *, space_id: str, entry_id: str, team_id: str) -> list[dict[str, str]]:
    if entry_id:
        return [{"type": "kb_entry", "id": entry_id}]
    if space_id or api.settings.default_space_id:
        return [{"type": "space", "id": space_id or api.settings.default_space_id}]
    return [{"type": "team", "id": team_id or api.settings.team_id}]


def _tree(api: LexiangClient, space_id: str, parent_id: str, depth: int, max_items: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for entry in api.list_entries(space_id=space_id, parent_id=parent_id, limit=max_items)[:max_items]:
        row = _entry_dict(entry)
        if depth > 1 and entry.entry_type == "folder":
            row["children"] = _tree(api, space_id, entry.id, depth - 1, max_items)
        rows.append(row)
    return rows


def _entry_dict(entry: Entry) -> dict[str, Any]:
    return {"id": entry.id, "name": entry.name, "entry_type": entry.entry_type, "has_children": entry.has_children, "parent_id": entry.parent_id, "created_at": entry.created_at, "updated_at": entry.updated_at}


def _looks_like_text(entry: dict[str, Any]) -> bool:
    value = (str(entry.get("name") or "") + " " + str(entry.get("download_url") or "")).lower()
    return any(suffix in value for suffix in (".txt", ".md", ".json", ".csv", ".log"))
