from pathlib import Path

from zhenhai_lexiang_mcp.settings import LexiangSettings, config_permission_is_private, read_values, write_values


def test_write_read_settings_and_private_mode(tmp_path: Path) -> None:
    path = tmp_path / "private" / ".env"
    write_values({"LEXIANG_APP_KEY": "key", "LEXIANG_APP_SECRET": "secret", "LEXIANG_TEAM_ID": "team", "LEXIANG_STAFF_ID": "staff"}, path)
    assert read_values(path)["LEXIANG_APP_SECRET"] == "secret"
    assert config_permission_is_private(path)
    assert LexiangSettings.load(path).missing(require_staff=True) == []


def test_missing_settings_names_are_safe(tmp_path: Path) -> None:
    path = tmp_path / ".env"
    write_values({"LEXIANG_APP_KEY": "YOUR_LEXIANG_APP_KEY"}, path)
    assert LexiangSettings.load(path).missing() == ["LEXIANG_APP_KEY", "LEXIANG_APP_SECRET", "LEXIANG_TEAM_ID"]
