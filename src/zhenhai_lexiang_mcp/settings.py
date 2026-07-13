"""Private local configuration helpers."""

from __future__ import annotations

import os
import stat
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values, set_key


DEFAULT_BASE_URL = "https://lxapi.lexiangla.com"


def config_path() -> Path:
    """Return the per-user config path without creating it."""
    override = os.environ.get("LEXIANG_CONFIG_PATH")
    if override:
        return Path(override).expanduser()
    if sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support" / "ZhenhaiLexiang"
    elif os.name == "nt":
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "ZhenhaiLexiang"
    else:
        root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "zhenhai-lexiang"
    return root / ".env"


def secure_config_permissions(path: Path) -> None:
    """Restrict config readability on POSIX; Windows uses the user profile ACL."""
    if os.name != "nt" and path.exists():
        path.chmod(0o600)


def config_permission_is_private(path: Path) -> bool:
    if not path.exists() or os.name == "nt":
        return path.exists()
    return not bool(stat.S_IMODE(path.stat().st_mode) & 0o077)


def read_values(path: Path | None = None) -> dict[str, str]:
    target = path or config_path()
    if not target.exists():
        return {}
    return {key: value for key, value in dotenv_values(target).items() if value is not None}


def write_values(values: dict[str, str], path: Path | None = None) -> Path:
    target = path or config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.touch(exist_ok=True)
    secure_config_permissions(target)
    for key, value in values.items():
        set_key(target, key, value, quote_mode="auto")
    secure_config_permissions(target)
    return target


@dataclass(frozen=True)
class LexiangSettings:
    app_key: str = ""
    app_secret: str = ""
    team_id: str = ""
    staff_id: str = ""
    default_space_id: str = ""
    base_url: str = DEFAULT_BASE_URL
    request_timeout: int = 60

    @classmethod
    def load(cls, path: Path | None = None) -> "LexiangSettings":
        values = {**read_values(path), **{k: v for k, v in os.environ.items() if k.startswith("LEXIANG_")}}
        try:
            timeout = int(values.get("LEXIANG_REQUEST_TIMEOUT", "60"))
        except ValueError:
            timeout = 60
        return cls(
            app_key=values.get("LEXIANG_APP_KEY", ""),
            app_secret=values.get("LEXIANG_APP_SECRET", ""),
            team_id=values.get("LEXIANG_TEAM_ID", ""),
            staff_id=values.get("LEXIANG_STAFF_ID", ""),
            default_space_id=values.get("LEXIANG_DEFAULT_SPACE_ID", ""),
            base_url=values.get("LEXIANG_BASE_URL", DEFAULT_BASE_URL).rstrip("/"),
            request_timeout=max(1, min(timeout, 300)),
        )

    def missing(self, *, require_team: bool = True, require_staff: bool = False) -> list[str]:
        required = {
            "LEXIANG_APP_KEY": self.app_key,
            "LEXIANG_APP_SECRET": self.app_secret,
        }
        if require_team:
            required["LEXIANG_TEAM_ID"] = self.team_id
        if require_staff:
            required["LEXIANG_STAFF_ID"] = self.staff_id
        return [key for key, value in required.items() if not value or value.startswith("YOUR_")]

    def require(self, *, require_team: bool = True, require_staff: bool = False) -> None:
        missing = self.missing(require_team=require_team, require_staff=require_staff)
        if missing:
            raise ConfigurationError("腾讯乐享配置不完整，缺少：" + "、".join(missing) + "。请运行 `lexiang-mcp configure`。")


class ConfigurationError(RuntimeError):
    """A safe, user-actionable configuration error."""
