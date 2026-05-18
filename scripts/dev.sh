#!/usr/bin/env bash
# Run API + web dev server together (two terminals in one script).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -d web/node_modules ]]; then
  echo "Installing web dependencies..."
  (cd web && npm install)
fi

echo "Starting API on :8080 and web dev server on :5173"
echo "Open http://localhost:5173"

trap 'kill 0' EXIT
(
  source .venv/bin/activate 2>/dev/null || true
  export DEVBOX_STORE=sqlite
  devbox api serve --host 127.0.0.1 --port 8080
) &
(
  cd web && npm run dev
) &
wait
