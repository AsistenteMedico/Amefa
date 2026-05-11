#!/usr/bin/env bash
# Usage: bash check_observability.sh [extra args for scripts/check_observability.py]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

python3 "$SCRIPT_DIR/scripts/check_observability.py" "$@"
