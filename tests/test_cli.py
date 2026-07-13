import sys

from zhenhai_lexiang_mcp.cli import _server_spec


def test_client_server_spec_uses_absolute_python_not_user_path() -> None:
    command, args = _server_spec()
    assert command == sys.executable
    assert args == ["-m", "zhenhai_lexiang_mcp.cli", "serve"]
