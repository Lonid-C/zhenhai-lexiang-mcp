"""Minimal read-only Tencent Lexiang Open API client."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import requests

from .settings import LexiangSettings


class LexiangError(RuntimeError):
    """A response that is safe to show to an MCP client."""


@dataclass(frozen=True)
class Entry:
    id: str
    name: str
    entry_type: str
    has_children: bool = False
    parent_id: str = ""
    created_at: str = ""
    updated_at: str = ""


class LexiangClient:
    def __init__(self, settings: LexiangSettings | None = None, session: requests.Session | None = None):
        self.settings = settings or LexiangSettings.load()
        self.session = session or requests.Session()
        self._token = ""
        self._token_expires_at = 0.0

    def _token_value(self, force_refresh: bool = False) -> str:
        self.settings.require(require_team=False)
        if not force_refresh and self._token and self._token_expires_at > time.time() + 120:
            return self._token
        response = self.session.post(
            self._url("/cgi-bin/token"),
            json={"grant_type": "client_credentials", "app_key": self.settings.app_key, "app_secret": self.settings.app_secret},
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=self.settings.request_timeout,
        )
        data = self._json(response, "获取乐享 access_token")
        token = str(data.get("access_token") or "")
        if not token:
            raise LexiangError("获取乐享 access_token 失败：响应未包含 access_token。")
        self._token = token
        self._token_expires_at = time.time() + int(data.get("expires_in") or 7200)
        return token

    def list_spaces(self, *, limit: int = 100) -> list[dict[str, str]]:
        self.settings.require(require_team=True)
        rows = self._request_json("GET", "/cgi-bin/v1/kb/spaces", params={"team_id": self.settings.team_id, "limit": min(max(limit, 1), 100)}).get("data") or []
        return [{"id": str(item.get("id") or ""), "name": str((item.get("attributes") or {}).get("name") or item.get("id") or "")} for item in rows]

    def list_entries(self, *, space_id: str, parent_id: str = "", limit: int = 100) -> list[Entry]:
        if not space_id:
            raise LexiangError("缺少乐享知识库 ID。")
        params = {"space_id": space_id, "limit": min(max(limit, 1), 100)}
        if parent_id:
            params["parent_id"] = parent_id
        data = self._request_json("GET", "/cgi-bin/v1/kb/entries", params=params)
        return [_entry(item) for item in (data.get("data") or [])]

    def ai_search(self, *, query: str, targets: list[dict[str, str]], top_n: int) -> list[dict[str, Any]]:
        self.settings.require(require_team=False, require_staff=True)
        if not query.strip():
            raise LexiangError("AI 搜索关键词不能为空。")
        data = self._request_json("POST", "/cgi-bin/v1/ai/search", json_body={"query": query.strip()[:1024], "targets": targets[:20], "top_n": min(max(top_n, 1), 50), "with_score": True}, staff_required=True)
        if data.get("code") not in (None, 0):
            raise LexiangError("乐享 AI 搜索失败：" + _brief(data))
        return [
            {"title": str(item.get("title") or ""), "content": str(item.get("content") or ""), "url": str(item.get("url") or ""), "score": _score(item.get("score"))}
            for item in ((data.get("data") or {}).get("list") or [])
        ]

    def search_entries(self, *, keyword: str, space_id: str = "", team_id: str = "", limit: int = 20) -> list[Entry]:
        self.settings.require(require_team=not bool(space_id), require_staff=True)
        body: dict[str, Any] = {"keyword": keyword[:200], "limit": min(max(limit, 1), 100)}
        if space_id:
            body["space_id"] = space_id
        else:
            body["team_id"] = team_id or self.settings.team_id
        data = self._request_json("POST", "/cgi-bin/v1/kb/entries/search", json_body=body, staff_required=True)
        return [_entry(item) for item in (data.get("data") or [])]

    def get_entry(self, entry_id: str) -> dict[str, Any]:
        if not entry_id:
            raise LexiangError("缺少乐享知识节点 ID。")
        return self._request_json("GET", f"/cgi-bin/v1/kb/entries/{entry_id}")

    def get_page_content(self, entry_id: str) -> str:
        data = self._request_json("GET", f"/cgi-bin/v1/kb/entries/{entry_id}/content", params={"content_type": "html"})
        return str(((data.get("data") or {}).get("attributes") or {}).get("html_content") or "")

    def download_entry_text(self, entry_id: str, *, max_bytes: int = 2_000_000) -> str:
        detail = self.get_entry(entry_id)
        url = _download_url(detail)
        if not url:
            raise LexiangError("该知识节点没有可下载链接。")
        response = self.session.get(url, timeout=self.settings.request_timeout, stream=True)
        if response.status_code != 200:
            raise LexiangError("下载乐享知识节点文件失败：HTTP " + str(response.status_code))
        content = response.content[: max_bytes + 1]
        if len(content) > max_bytes:
            raise LexiangError(f"知识节点内容超过 {max_bytes} 字节，已停止下载。")
        for encoding in ("utf-8", "utf-8-sig", "gb18030"):
            try:
                return content.decode(encoding)
            except UnicodeDecodeError:
                pass
        return content.decode("utf-8", errors="replace")

    def _request_json(self, method: str, path: str, *, params: dict[str, Any] | None = None, json_body: dict[str, Any] | None = None, staff_required: bool = False, retried: bool = False) -> dict[str, Any]:
        headers = {"Authorization": "Bearer " + self._token_value(force_refresh=retried), "Accept": "application/json"}
        if json_body is not None:
            headers["Content-Type"] = "application/json; charset=utf-8"
        if staff_required:
            headers["x-staff-id"] = self.settings.staff_id
        response = self.session.request(method, self._url(path), params=params, json=json_body, headers=headers, timeout=self.settings.request_timeout)
        if response.status_code == 401 and not retried:
            return self._request_json(method, path, params=params, json_body=json_body, staff_required=staff_required, retried=True)
        return self._json(response, f"乐享接口请求失败 {method} {path}")

    def _json(self, response: requests.Response, action: str) -> dict[str, Any]:
        if not 200 <= response.status_code < 300:
            raise LexiangError(f"{action}：HTTP {response.status_code}。{_brief_response(response)}")
        try:
            data = response.json()
        except ValueError as exc:
            raise LexiangError(f"{action}：响应不是 JSON。") from exc
        return data if isinstance(data, dict) else {}

    def _url(self, path: str) -> str:
        return self.settings.base_url.rstrip("/") + "/" + path.lstrip("/")


def _entry(item: dict[str, Any]) -> Entry:
    attrs = item.get("attributes") or {}
    return Entry(str(item.get("id") or ""), str(attrs.get("name") or ""), str(attrs.get("entry_type") or ""), bool(attrs.get("has_children")), str(((item.get("relationships") or {}).get("parent_entry", {}).get("data", {}) or {}).get("id") or ""), str(attrs.get("created_at") or ""), str(attrs.get("updated_at") or ""))


def _download_url(detail: dict[str, Any]) -> str:
    return str((detail.get("links") or {}).get("download") or ((detail.get("data") or {}).get("links") or {}).get("download") or "")


def _score(value: Any) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _brief(value: dict[str, Any]) -> str:
    message = str(value.get("message") or value.get("msg") or value.get("code") or "未知错误")
    return message[:300]


def _brief_response(response: requests.Response) -> str:
    try:
        return _brief(response.json())
    except ValueError:
        return response.text[:300]
