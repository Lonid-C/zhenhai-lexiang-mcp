"""Fail a release if it contains credentials, environment files, or removed services."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_PATHS = {".env", "src/config.py", "src/tos_storage.py"}
FORBIDDEN_TEXT = ("TOS_ACCESS_KEY", "MINIMAX_API_KEY", "DEEPSEEK_API_KEY", "VOLCENGINE_API_KEY")
SECRET_VALUE = re.compile(r"(?:app_secret|secret_access_key|api[_-]?key)\s*[:=]\s*['\"]?(?!YOUR_|REDACTED|<)[A-Za-z0-9_\-]{16,}", re.I)


def tracked_files() -> list[Path]:
    result = subprocess.run(["git", "ls-files"], cwd=ROOT, check=True, capture_output=True, text=True)
    return [ROOT / line for line in result.stdout.splitlines()]


def main() -> None:
    failures: list[str] = []
    for path in tracked_files():
        relative = path.relative_to(ROOT).as_posix()
        if path.name == ".env" or relative in FORBIDDEN_PATHS:
            failures.append(f"forbidden file: {relative}")
            continue
        if not path.is_file() or path.suffix.lower() in {".png", ".jpg", ".zip", ".whl"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if relative != "scripts/security_check.py":
            for marker in FORBIDDEN_TEXT:
                if marker in text:
                    failures.append(f"removed-service setting in {relative}: {marker}")
        if SECRET_VALUE.search(text) and path.name != ".env.example":
            failures.append(f"possible secret value in {relative}")
    if failures:
        print("Security check failed:", *failures, sep="\n- ", file=sys.stderr)
        raise SystemExit(1)
    print("Security check passed.")


if __name__ == "__main__":
    main()
