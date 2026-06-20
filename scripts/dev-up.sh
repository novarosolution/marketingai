#!/usr/bin/env bash
# Start MongoDB (if needed), backend, and frontend for local dev.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

if ! lsof -ti:27017 >/dev/null 2>&1; then
  echo "Starting MongoDB…"
  if command -v brew >/dev/null 2>&1; then
    brew services start mongodb-community 2>/dev/null || true
  fi
  if ! lsof -ti:27017 >/dev/null 2>&1; then
    mkdir -p /opt/homebrew/var/mongodb /opt/homebrew/var/log/mongodb 2>/dev/null || true
    mongod --dbpath /opt/homebrew/var/mongodb --fork --logpath /tmp/novaro-mongod.log 2>/dev/null || \
      mongod --dbpath "$HOME/data/db" --fork --logpath /tmp/novaro-mongod.log
  fi
fi

if ! lsof -ti:8000 >/dev/null 2>&1; then
  echo "Starting backend on :8000…"
  (cd "$ROOT/backend" && python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload) &
  sleep 2
fi

# Ensure founder account exists (safe to re-run)
if lsof -ti:27017 >/dev/null 2>&1; then
  (cd "$ROOT/backend" && python3 scripts/ensure_founder.py 2>/dev/null) || true
fi

if ! lsof -ti:3000 >/dev/null 2>&1; then
  echo "Starting frontend on :3000…"
  rm -rf "$ROOT/frontend/.next"
  (cd "$ROOT/frontend" && npm run dev) &
fi

echo "Waiting for services…"
for i in $(seq 1 30); do
  curl -sf http://127.0.0.1:8000/health >/dev/null 2>&1 && break
  sleep 1
done
curl -sf http://127.0.0.1:8000/health && echo ""
echo ""
echo "Dashboard: http://localhost:3000/login"
echo "Founder login: chaudharykuldip453@gmail.com"
echo ""
AVAIL=$(df -h / | awk 'NR==2 {print $4}')
echo "Disk free: $AVAIL (keep >2GB for Next.js dev)"
