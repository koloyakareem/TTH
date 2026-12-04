#!/usr/bin/env bash
# Launch the TapToHunt dashboard.
set -euo pipefail
cd "$(dirname "$0")/.."
PORT="${DASH_PORT:-8777}"
URL="http://127.0.0.1:${PORT}"
echo "TapToHunt -> ${URL}"
( sleep 1.5; command -v xdg-open >/dev/null && xdg-open "${URL}" >/dev/null 2>&1 || true ) &
# Detect Python command (python3 for Linux/macOS, python for Windows)
if command -v python3 &>/dev/null; then
    PYTHON_CMD="python3"
elif command -v python &>/dev/null; then
    PYTHON_CMD="python"
else
    echo "Error: Python is not installed or not in your PATH."
    exit 1
fi

# Start the server using the detected command
exec $PYTHON_CMD dashboard/server.py --port "${PORT}" "$@"
