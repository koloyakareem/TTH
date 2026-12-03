#!/usr/bin/env bash
# Keep the TapToHunt dashboard alive. Restarts the server if it exits.
set -u
cd "$(dirname "$0")/.." || exit 1
PORT="${DASH_PORT:-9000}"
echo "[serve] workspace=$(pwd) port=$PORT"
while true; do
  python3 dashboard/server.py --port "$PORT"
  code=$?
  echo "[serve] dashboard exited (code=$code); restarting in 2s" >&2
  sleep 2
done
