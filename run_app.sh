#!/bin/bash
# Starts the backend (port 8000) and the web app (port 5173). Press Ctrl+C to stop both.
# Use:  ./run_app.sh          your own cases, in backend/var
#       ./run_app.sh demo     the demo account's finished cases, in backend/var/dev (sign-in details: backend/var/dev/login.txt)
set -e
cd "$(dirname "$0")"
PYTHON="${PYTHON:-$HOME/.venvs/finerint/bin/python}"
[ "$1" = "demo" ] && export DATA_DIR="$PWD/backend/var/dev"
for port in 8000 5173; do
  if lsof -tiTCP:$port -sTCP:LISTEN >/dev/null; then echo "Port $port is already in use. Stop that program first."; exit 1; fi
done
[ -d frontend/node_modules ] || (cd frontend && npm install)
(cd frontend && npm run build)
trap 'kill 0' EXIT
(cd backend && "$PYTHON" -m uvicorn app.main:app --port 8000) &
(cd frontend && npm start) &
echo "Open http://localhost:5173"
wait
