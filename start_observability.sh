#!/usr/bin/env bash
# AMEFA Observability Launcher
# Usage: bash start_observability.sh [up|down|logs|restart|check|upcheck] [production|staging]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CMD="${1:-upcheck}"
PROFILE="${2:-production}"

bash "$SCRIPT_DIR/scripts/run_observability.sh" "$CMD" "$PROFILE"
