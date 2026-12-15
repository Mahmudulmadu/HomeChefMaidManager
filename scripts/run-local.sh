#!/usr/bin/env bash
# Run the whole HomeChef AI app on http://localhost:8000 with one command.
# Builds the web app, copies it into the API, and starts the API (which also serves the pages).
# With no AZURE_OPENAI_ENDPOINT set (in the environment or a root .env file) it runs in fake-AI mode.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ -f .env ]; then set -a; . ./.env; set +a; fi
PORT="${PORT:-8000}"

# Python virtual environment for the API
if [ -x apps/api/.venv/Scripts/python.exe ]; then PY=apps/api/.venv/Scripts/python.exe
elif [ -x apps/api/.venv/bin/python ]; then PY=apps/api/.venv/bin/python
else
  echo "Creating the API virtual environment…"
  if command -v py >/dev/null 2>&1; then py -3.13 -m venv apps/api/.venv; else python3 -m venv apps/api/.venv; fi
  if [ -x apps/api/.venv/Scripts/python.exe ]; then PY=apps/api/.venv/Scripts/python.exe; else PY=apps/api/.venv/bin/python; fi
  "$PY" -m pip install --upgrade pip >/dev/null
fi
# (Re)install the API dependencies when the venv is new or pyproject.toml changed since the last install.
STAMP=apps/api/.venv/.deps-installed
if [ ! -f "$STAMP" ] || [ apps/api/pyproject.toml -nt "$STAMP" ]; then
  echo "Installing the API dependencies…"
  "$PY" -m pip install -e "apps/api[dev]"
  touch "$STAMP"
fi

# Web app: install, build (static export) and copy into the API
if [ ! -d apps/web/node_modules ]; then (cd apps/web && npm ci); fi
(cd apps/web && npm run build)
rm -rf apps/api/static
cp -r apps/web/out apps/api/static

MODE="fake"; [ -n "${AZURE_OPENAI_ENDPOINT:-}" ] && MODE="azure"
echo
echo "HomeChef AI → http://localhost:${PORT}   (AI mode: ${LLM_MODE:-$MODE})"
echo
cd apps/api
exec "../../$PY" -m uvicorn homechef.main:app --host 127.0.0.1 --port "$PORT"
