#!/usr/bin/env bash
# Start MongoDB (if needed), backend, and frontend for local dev.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RUN_DIR="${NOVARO_RUN_DIR:-/tmp/novaro-dev}"
mkdir -p "$RUN_DIR"

start_mongo() {
  if lsof -ti:27017 >/dev/null 2>&1; then
    return 0
  fi
  echo "Starting MongoDB…"
  if command -v brew >/dev/null 2>&1; then
    brew services start mongodb-community 2>/dev/null || true
    sleep 2
  fi
  if lsof -ti:27017 >/dev/null 2>&1; then
    return 0
  fi
  mkdir -p /opt/homebrew/var/mongodb /opt/homebrew/var/log/mongodb 2>/dev/null || true
  mongod --dbpath /opt/homebrew/var/mongodb --fork --logpath "$RUN_DIR/mongod.log" 2>/dev/null || \
    mongod --dbpath "$HOME/data/db" --fork --logpath "$RUN_DIR/mongod.log"
}

start_backend() {
  if lsof -ti:8000 >/dev/null 2>&1; then
    echo "Backend already running on :8000"
    return 0
  fi
  echo "Starting backend on :8000…"
  (cd "$ROOT/backend" && nohup python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload \
    >"$RUN_DIR/backend.log" 2>&1 & echo $! >"$RUN_DIR/backend.pid")
}

start_frontend() {
  if lsof -ti:3000 >/dev/null 2>&1; then
    echo "Frontend already running on :3000"
    return 0
  fi
  echo "Starting frontend on :3000…"
  (cd "$ROOT/frontend" && nohup npm run dev >"$RUN_DIR/frontend.log" 2>&1 & echo $! >"$RUN_DIR/frontend.pid")
}

start_mongo

if lsof -ti:27017 >/dev/null 2>&1; then
  (cd "$ROOT/backend" && python3 scripts/ensure_founder.py) || {
    echo "Warning: ensure_founder failed — check $RUN_DIR/backend.log after backend starts"
  }
  CLIENT_COUNT="$(cd "$ROOT/backend" && python3 - <<'PY' 2>/dev/null || echo 0
import asyncio, os, sys
sys.path.insert(0, ".")
from app.db import close_db, connect_db, get_client

async def main():
    await connect_db()
    db = get_client().get_default_database()
    print(await db.clients.count_documents({}))
    await close_db()

asyncio.run(main())
PY
)"
  if [ "${CLIENT_COUNT:-0}" = "0" ]; then
    echo "No demo clients found — seeding database…"
    (cd "$ROOT/backend" && python3 -m app.seed) || echo "Seed failed — run: cd backend && python3 -m app.seed"
  fi
fi

start_backend
start_frontend

echo "Waiting for services…"
for _ in $(seq 1 45); do
  curl -sf http://127.0.0.1:8000/health >/dev/null 2>&1 && break
  sleep 1
done
for _ in $(seq 1 45); do
  curl -sf http://127.0.0.1:3000 >/dev/null 2>&1 && break
  sleep 1
done

curl -sf http://127.0.0.1:8000/health && echo ""
echo ""
echo "Dashboard: http://localhost:3000/login"
echo "Founder login: chaudharykuldip453@gmail.com"
echo "Logs: $RUN_DIR/backend.log  $RUN_DIR/frontend.log"
echo "Stop: bash scripts/dev-down.sh"
echo ""
AVAIL=$(df -h / | awk 'NR==2 {print $4}')
echo "Disk free: $AVAIL (keep >2GB for Next.js dev)"
