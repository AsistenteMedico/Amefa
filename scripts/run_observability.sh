#!/usr/bin/env bash
# run_observability.sh — Start/stop observability stack (Prometheus, Alertmanager, Grafana).
# Usage: bash scripts/run_observability.sh [up|down|logs|restart] [production|staging]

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

echo "[run_observability] command=$CMD profile=$PROFILE rules=$ALERT_RULES_FILE"

case "$CMD" in
  up)
    ALERT_RULES_FILE="$ALERT_RULES_FILE" docker compose -f "$COMPOSE_FILE" up -d
    echo "[run_observability] Stack running:"
    echo "  - Prometheus:  http://localhost:9090"
    echo "  - Alertmanager: http://localhost:9093"
    echo "  - Grafana:     http://localhost:3000 (admin/admin)"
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
    echo "Usage: bash scripts/run_observability.sh [up|down|logs|restart] [production|staging]"
    exit 1
    ;;
esac
