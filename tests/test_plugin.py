import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_codex_plugin_manifest_and_mcp_declaration() -> None:
    manifest = json.loads((ROOT / ".codex-plugin" / "plugin.json").read_text())
    mcp = json.loads((ROOT / ".mcp.json").read_text())
    assert manifest["name"] == "zhenhai-lexiang-mcp"
    assert manifest["mcpServers"] == "./.mcp.json"
    assert manifest["version"] == "0.1.0"
    assert mcp["mcpServers"]["zhenhai-lexiang"]["command"] == "lexiang-mcp"
