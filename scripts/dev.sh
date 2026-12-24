#!/usr/bin/env bash
# Run the local development stack: migrate, then the FastAPI backend with
# reload and the Vite dev server. Ctrl-C stops both.
set -euo pipefail

repo_root=$(git rev-parse --show-toplevel)
cd "$repo_root"

python_pid=""
vite_pid=""

cleanup() {
  trap - INT TERM EXIT
  [ -n "$vite_pid" ] && kill "$vite_pid" 2>/dev/null || true
  [ -n "$python_pid" ] && kill "$python_pid" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

echo "applying database migrations..."
uv run alembic upgrade head

echo "starting backend on http://127.0.0.1:8000 ..."
uv run uvicorn groundwork.main:app --host 127.0.0.1 --port 8000 --reload &
python_pid=$!

echo "starting frontend on http://127.0.0.1:5173 ..."
pnpm --dir frontend dev &
vite_pid=$!

# macOS ships bash 3.2, which has no `wait -n`. Poll both children instead and
# let the EXIT trap stop whichever one is still running when the other exits.
while kill -0 "$python_pid" 2>/dev/null && kill -0 "$vite_pid" 2>/dev/null; do
  sleep 1
done
