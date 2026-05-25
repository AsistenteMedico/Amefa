#!/usr/bin/env bash
# Usage: bash smoke_test_backend.sh [extra args for scripts/smoke_test_backend.py]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -x "$SCRIPT_DIR/.venv/bin/python" ]]; then
    "$SCRIPT_DIR/.venv/bin/python" "$SCRIPT_DIR/scripts/smoke_test_backend.py" "$@"
else
    python3 "$SCRIPT_DIR/scripts/smoke_test_backend.py" "$@"
fi