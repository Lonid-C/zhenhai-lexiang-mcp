#!/usr/bin/env sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PYTHON=${PYTHON:-python3}

"$PYTHON" -m pip install --user "$ROOT"
if ! command -v lexiang-mcp >/dev/null 2>&1; then
  echo "安装完成，但 Python 用户脚本目录可能不在 PATH 中。请将其加入 PATH 后运行 lexiang-mcp configure。" >&2
  exit 1
fi
lexiang-mcp configure
lexiang-mcp doctor
