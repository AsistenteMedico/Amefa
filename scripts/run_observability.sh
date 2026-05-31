#!/usr/bin/env bash
# run_observability.sh — Start/stop/check observability stack (Prometheus, Alertmanager, Grafana).
# Usage: bash scripts/run_observability.sh [up|down|logs|restart|check|upcheck] [production|staging]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
COMPOSE_FILE="$PROJECT_ROOT/docker-compose.observability.yml"
CMD="${1:-up}"
PROFILE="${2:-production}"
ALERTMANAGER_CONFIG_FILE="${ALERTMANAGER_CONFIG_FILE:-./docs/observability/stack/alertmanager/alertmanager.yml}"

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

if [[ ! -f "$PROJECT_ROOT/${ALERTMANAGER_CONFIG_FILE#./}" ]]; then
  echo "[ERROR] Alertmanager config file not found: $ALERTMANAGER_CONFIG_FILE"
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

  "$CHECK_PYTHON" "$PROJECT_ROOT/scripts/check_observability.py"
}

echo "[run_observability] command=$CMD profile=$PROFILE rules=$ALERT_RULES_FILE alertmanager_cfg=$ALERTMANAGER_CONFIG_FILE"

progress_bar() {
  local current="$1"
  local total="$2"
  local width=24

  if [[ "$total" -le 0 ]]; then
    total=1
  fi

  if [[ "$current" -lt 0 ]]; then
    current=0
  fi
  if [[ "$current" -gt "$total" ]]; then
    current="$total"
  fi

  local filled=$((current * width / total))
  local empty=$((width - filled))
  local bar=""

  for ((i = 0; i < filled; i++)); do
    bar+="#"
  done
  for ((i = 0; i < empty; i++)); do
    bar+="-"
  done

  local percent=$((current * 100 / total))
  printf "[%s] %3d%%" "$bar" "$percent"
}

print_stage() {
  local stage="$1"
  local message="$2"
  echo ""
  echo "[$stage] $message"
}

case "$CMD" in
  up)
    ALERT_RULES_FILE="$ALERT_RULES_FILE" ALERTMANAGER_CONFIG_FILE="$ALERTMANAGER_CONFIG_FILE" docker compose -f "$COMPOSE_FILE" up -d
    echo "[run_observability] Stack running:"
    echo "  - Prometheus:  http://localhost:9090"
    echo "  - Alertmanager: http://localhost:9093"
    echo "  - Grafana:     http://localhost:3000 (admin/admin)"
    ;;
  check)
    run_observability_check
    ;;
  upcheck)
    max_wait="${OBS_CHECK_MAX_WAIT_SECONDS:-90}"
    sleep_step="${OBS_CHECK_RETRY_SECONDS:-5}"
    elapsed=0
    attempt=0

    print_stage "1/3" "levantando stack de observabilidad"
    ALERT_RULES_FILE="$ALERT_RULES_FILE" ALERTMANAGER_CONFIG_FILE="$ALERTMANAGER_CONFIG_FILE" docker compose -f "$COMPOSE_FILE" up -d

    print_stage "2/3" "esperando servicios (timeout visible: ${max_wait}s, reintento: ${sleep_step}s)"
    echo "[run_observability] progresando hasta que Prometheus/Alertmanager/Grafana respondan"

    print_stage "3/3" "validando salud del stack"
    while true; do
      attempt=$((attempt + 1))
      progress="$(progress_bar "$elapsed" "$max_wait")"
      echo "[run_observability] intento #${attempt}  ${progress}  (${elapsed}s/${max_wait}s)"

      if run_observability_check; then
        progress="$(progress_bar "$max_wait" "$max_wait")"
        echo "[run_observability] completado ${progress}"
        break
      fi

      elapsed=$((elapsed + sleep_step))
      if [[ "$elapsed" -ge "$max_wait" ]]; then
        progress="$(progress_bar "$max_wait" "$max_wait")"
        echo "[run_observability] completado ${progress}"
        echo "[ERROR] Observability health-check did not pass within ${max_wait}s"
        exit 1
      fi

      echo "[run_observability] esperando ${sleep_step}s antes del siguiente intento..."
      sleep "$sleep_step"
    done

    echo "[run_observability] listo: stack levantado y validado"
    ;;
  down)
    ALERT_RULES_FILE="$ALERT_RULES_FILE" ALERTMANAGER_CONFIG_FILE="$ALERTMANAGER_CONFIG_FILE" docker compose -f "$COMPOSE_FILE" down
    ;;
  logs)
    ALERT_RULES_FILE="$ALERT_RULES_FILE" ALERTMANAGER_CONFIG_FILE="$ALERTMANAGER_CONFIG_FILE" docker compose -f "$COMPOSE_FILE" logs -f
    ;;
  restart)
    ALERT_RULES_FILE="$ALERT_RULES_FILE" ALERTMANAGER_CONFIG_FILE="$ALERTMANAGER_CONFIG_FILE" docker compose -f "$COMPOSE_FILE" restart
    ;;
  *)
    echo "Usage: bash scripts/run_observability.sh [up|down|logs|restart|check|upcheck] [production|staging]"
    exit 1
    ;;
esac
