#!/usr/bin/env bash
# 一键启动 Pace 本地版：自动打开浏览器，Ctrl+C 停止
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PACE_PORT:-8765}"

if ! command -v python3 >/dev/null 2>&1; then
  echo "需要 Python 3（自带 sqlite3 即可，无需安装任何依赖）" >&2
  exit 1
fi

python3 -m app.server --port "$PORT" &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null || true' EXIT INT TERM

sleep 1
if command -v open >/dev/null 2>&1; then
  open "http://127.0.0.1:${PORT}"
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "http://127.0.0.1:${PORT}" >/dev/null 2>&1 || true
fi
wait "$SERVER_PID"
