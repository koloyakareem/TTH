#!/usr/bin/env bash
# Launch the Hunt Console dashboard.
set -euo pipefail
cd "$(dirname "$0")/.."
PORT="${DASH_PORT:-8777}"
URL="http://127.0.0.1:${PORT}"
echo "Hunt Console -> ${URL}"
( sleep 1.5; command -v xdg-open >/dev/null && xdg-open "${URL}" >/dev/null 2>&1 || true ) &
exec python3 dashboard/server.py --port "${PORT}" "$@"
