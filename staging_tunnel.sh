#!/usr/bin/env bash
# Usage: bash staging_tunnel.sh [start|status|stop] [extra args for scripts/staging_tunnel.py]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -x "$SCRIPT_DIR/.venv/bin/python" ]]; then
    "$SCRIPT_DIR/.venv/bin/python" "$SCRIPT_DIR/scripts/staging_tunnel.py" "$@"
else
    python3 "$SCRIPT_DIR/scripts/staging_tunnel.py" "$@"
fi