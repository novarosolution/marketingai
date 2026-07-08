#!/usr/bin/env bash
# Stop dev servers started by dev-up.sh
set -euo pipefail
RUN_DIR="${NOVARO_RUN_DIR:-/tmp/novaro-dev}"

stop_pid_file() {
  local name="$1"
  local file="$RUN_DIR/$name.pid"
  if [ -f "$file" ]; then
    local pid
    pid="$(cat "$file")"
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
      echo "Stopped $name (pid $pid)"
    fi
    rm -f "$file"
  fi
}

for port in 3000 8000; do
  pids="$(lsof -ti:"$port" 2>/dev/null || true)"
  if [ -n "$pids" ]; then
    echo "Stopping process on :$port"
    kill $pids 2>/dev/null || true
  fi
done

stop_pid_file backend
stop_pid_file frontend

echo "Done. MongoDB left running (stop with: brew services stop mongodb-community)"
