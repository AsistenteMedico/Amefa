#!/usr/bin/env bash
# Usage: bash test_alert_routing.sh [extra args for scripts/test_alert_routing.py]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

python3 "$SCRIPT_DIR/scripts/test_alert_routing.py" "$@"
