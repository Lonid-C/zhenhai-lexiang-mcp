from zhenhai_lexiang_mcp.server import get_kb_entry, list_kb_tree, rag_search


def test_server_returns_safe_configuration_error_without_traceback() -> None:
    response = list_kb_tree()
    assert response["ok"] is False
    assert "Traceback" not in response["error"]


def test_server_exposes_three_public_tools() -> None:
    # Calls remain intentionally separate: these are the three public operations.
    assert callable(list_kb_tree)
    assert callable(rag_search)
    assert callable(get_kb_entry)
