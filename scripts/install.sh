#!/usr/bin/env sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)

if [ "$(uname)" = "Darwin" ]; then
  DATA_DIR="$HOME/Library/Application Support/ZhenhaiLexiang"
else
  DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/zhenhai-lexiang-mcp"
fi
VENV="$DATA_DIR/venv"

if [ -n "${PYTHON:-}" ]; then
  CANDIDATES="$PYTHON"
else
  CANDIDATES="python3.13 python3.12 python3.11 python3.10 python3"
fi
PYTHON=""
for candidate in $CANDIDATES; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys; raise SystemExit(sys.version_info < (3, 10))'; then
    PYTHON=$(command -v "$candidate")
    break
  fi
done
if [ -z "$PYTHON" ]; then
  echo "需要 Python 3.10 或更高版本。请安装后重新双击此文件。" >&2
  exit 1
fi

echo "正在准备本地运行环境，请稍候…"
mkdir -p "$DATA_DIR"
"$PYTHON" -m venv "$VENV"
"$VENV/bin/python" -m pip install --upgrade pip >/dev/null
"$VENV/bin/python" -m pip install "$ROOT" >/dev/null
exec "$VENV/bin/lexiang-mcp" setup
