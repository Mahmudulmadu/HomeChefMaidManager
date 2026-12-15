#!/usr/bin/env bash
# Development mode with hot reload:
#   API  → http://localhost:8000 (uvicorn --reload)
#   Web  → http://localhost:3000 (next dev; calls the API on :8000, allowed by CORS_ORIGINS)
# Stop both with Ctrl+C. Run scripts/run-local.sh once first so the virtual environment exists.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [ -f .env ]; then set -a; . ./.env; set +a; fi
if [ -x apps/api/.venv/Scripts/python.exe ]; then PY="$ROOT/apps/api/.venv/Scripts/python.exe"; else PY="$ROOT/apps/api/.venv/bin/python"; fi

(cd apps/api && "$PY" -m uvicorn homechef.main:app --reload --port 8000) &
API_PID=$!
trap 'kill $API_PID 2>/dev/null || true' EXIT INT TERM

cd apps/web
NEXT_PUBLIC_API_BASE="http://localhost:8000" npm run dev
