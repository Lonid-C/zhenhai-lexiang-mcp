from typing import Any

from zhenhai_lexiang_mcp.client import Entry, LexiangError
from zhenhai_lexiang_mcp.tools import get_kb_entry, list_kb_tree, rag_search


class FakeSettings:
    default_space_id = "space"
    team_id = "team"


class FakeClient:
    settings = FakeSettings()

    def list_entries(self, **_: Any) -> list[Entry]:
        return [Entry("folder", "Folder", "folder", True), Entry("file", "note.txt", "file")]

    def ai_search(self, **_: Any) -> list[dict[str, Any]]:
        raise LexiangError("AI 搜索未授权")

    def search_entries(self, **_: Any) -> list[Entry]:
        return [Entry("fallback", "fallback", "page")]

    def get_entry(self, _: str) -> dict[str, Any]:
        return {"data": {"id": "page", "attributes": {"name": "Page", "entry_type": "page"}, "links": {"download": "https://example.invalid"}}}

    def get_page_content(self, _: str) -> str:
        return "<p>safe content</p>"


def test_tree_recurses_and_has_no_raw_response() -> None:
    data = list_kb_tree(depth=2, client=FakeClient())
    assert data["entries"][0]["children"]
    assert "raw" not in str(data)


def test_search_falls_back_to_entry_search() -> None:
    data = rag_search(query="test", client=FakeClient())
    assert data["mode"] == "entry_search_fallback"
    assert data["results"][0]["id"] == "fallback"


def test_page_content_does_not_return_upstream_raw() -> None:
    data = get_kb_entry(entry_id="page", client=FakeClient())
    assert data["content"] == "<p>safe content</p>"
    assert "raw" not in data
