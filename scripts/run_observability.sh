#!/usr/bin/env bash
# run_observability.sh — Start/stop/check observability stack (Prometheus, Alertmanager, Grafana).
# Usage: bash scripts/run_observability.sh [up|down|logs|restart|check|upcheck] [production|staging]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
COMPOSE_FILE="$PROJECT_ROOT/docker-compose.observability.yml"
CMD="${1:-up}"
PROFILE="${2:-production}"

case "$PROFILE" in
  production)
    ALERT_RULES_FILE="./docs/observability/prometheus_alert_rules.production.yml"
    ;;
  staging)
    ALERT_RULES_FILE="./docs/observability/prometheus_alert_rules.staging.yml"
    ;;
  *)
    echo "[ERROR] Invalid profile: $PROFILE"
    echo "        Allowed: production | staging"
    exit 1
    ;;
esac

if [[ ! -f "$PROJECT_ROOT/${ALERT_RULES_FILE#./}" ]]; then
  echo "[ERROR] Alert rules file not found: $ALERT_RULES_FILE"
  exit 1
fi

if [[ -x "$PROJECT_ROOT/.venv/Scripts/python.exe" ]]; then
  CHECK_PYTHON="$PROJECT_ROOT/.venv/Scripts/python.exe"
elif command -v python3 >/dev/null 2>&1; then
  CHECK_PYTHON="python3"
elif command -v python >/dev/null 2>&1; then
  CHECK_PYTHON="python"
else
  CHECK_PYTHON=""
fi

run_observability_check() {
  if [[ -z "$CHECK_PYTHON" ]]; then
    echo "[ERROR] Python not found to run scripts/check_observability.py"
    return 1
  fi

  if [[ "$CHECK_PYTHON" == *" "* ]]; then
    "$CHECK_PYTHON" "$PROJECT_ROOT/scripts/check_observability.py"
  else
    "$CHECK_PYTHON" "$PROJECT_ROOT/scripts/check_observability.py"
  fi
}

echo "[run_observability] command=$CMD profile=$PROFILE rules=$ALERT_RULES_FILE"

case "$CMD" in
  up)
    ALERT_RULES_FILE="$ALERT_RULES_FILE" docker compose -f "$COMPOSE_FILE" up -d
    echo "[run_observability] Stack running:"
    echo "  - Prometheus:  http://localhost:9090"
    echo "  - Alertmanager: http://localhost:9093"
    echo "  - Grafana:     http://localhost:3000 (admin/admin)"
    ;;
  check)
    run_observability_check
    ;;
  upcheck)
    ALERT_RULES_FILE="$ALERT_RULES_FILE" docker compose -f "$COMPOSE_FILE" up -d
    echo "[run_observability] Waiting for observability services to become healthy..."
    max_wait="${OBS_CHECK_MAX_WAIT_SECONDS:-90}"
    sleep_step="${OBS_CHECK_RETRY_SECONDS:-5}"
    elapsed=0
    while true; do
      if run_observability_check; then
        break
      fi
      elapsed=$((elapsed + sleep_step))
      if [[ "$elapsed" -ge "$max_wait" ]]; then
        echo "[ERROR] Observability health-check did not pass within ${max_wait}s"
        exit 1
      fi
      sleep "$sleep_step"
    done
    ;;
  down)
    ALERT_RULES_FILE="$ALERT_RULES_FILE" docker compose -f "$COMPOSE_FILE" down
    ;;
  logs)
    ALERT_RULES_FILE="$ALERT_RULES_FILE" docker compose -f "$COMPOSE_FILE" logs -f
    ;;
  restart)
    ALERT_RULES_FILE="$ALERT_RULES_FILE" docker compose -f "$COMPOSE_FILE" restart
    ;;
  *)
    echo "Usage: bash scripts/run_observability.sh [up|down|logs|restart|check|upcheck] [production|staging]"
    exit 1
    ;;
esac
