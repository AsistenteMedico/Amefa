#!/usr/bin/env bash
# test_integration.sh — Full integration test without ESP32 hardware.
#
# Steps:
#   1. Start backend stack (unless SKIP_START=true)
#   2. Poll /health until ready (up to 60 s)
#   3. Run simulate_device.py and validate response fields
#   4. Stop backend (unless SKIP_STOP=true)
#
# Exit codes: 0 = all passed, 1 = failure

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
COMPOSE_FILE="$PROJECT_ROOT/docker-compose.prod.yml"
ENV_FILE="$PROJECT_ROOT/.env"

BACKEND_URL="${BACKEND_URL:-https://localhost}"
DEVICE_ID="${DEVICE_ID:-simulator-001}"
SKIP_START="${SKIP_START:-false}"
SKIP_STOP="${SKIP_STOP:-false}"

PASSED=0
FAILED=0

pass() { echo "[PASS] $1"; PASSED=$((PASSED + 1)); }
fail() { echo "[FAIL] $1"; FAILED=$((FAILED + 1)); }

# ─── 1. Start stack ───────────────────────────────────────────────────────────

if [[ "$SKIP_START" != "true" ]]; then
    echo "[integration] Starting backend stack..."
    bash "$SCRIPT_DIR/run_backend.sh" up
fi

# ─── 2. Wait for /health ──────────────────────────────────────────────────────

echo "[integration] Polling $BACKEND_URL/health ..."
READY=false
for i in {1..60}; do
    CODE=$(curl -sk -o /dev/null -w "%{http_code}" "$BACKEND_URL/health" || echo "000")
    if [[ "$CODE" == "200" ]]; then
        echo "[integration] Backend ready after ${i}s"
        READY=true
        break
    fi
    sleep 1
done

if [[ "$READY" != "true" ]]; then
    fail "/health never returned 200 within 60 s"
    [[ "$SKIP_STOP" != "true" ]] && bash "$SCRIPT_DIR/run_backend.sh" down
    exit 1
fi

# ─── 3. Run simulator and capture output ─────────────────────────────────────

echo "[integration] Running simulate_device.py ..."
SIM_OUTPUT=$(BACKEND_URL="$BACKEND_URL" DEVICE_ID="$DEVICE_ID" VERIFY_SSL=false \
    python3 "$SCRIPT_DIR/simulate_device.py" 2>&1) || {
    fail "simulate_device.py exited with error"
    echo "$SIM_OUTPUT"
    [[ "$SKIP_STOP" != "true" ]] && bash "$SCRIPT_DIR/run_backend.sh" down
    exit 1
}

echo "$SIM_OUTPUT"

# ─── 4. Validate output fields ────────────────────────────────────────────────

check_field() {
    local field="$1"
    if echo "$SIM_OUTPUT" | grep -q "$field"; then
        pass "Field '$field' present in output"
    else
        fail "Field '$field' MISSING from output"
    fi
}

check_field "status=processed"
check_field "record_id="
check_field "duration="
check_field "ai_label="
check_field "ai_confidence="
check_field "size_bytes="
check_field "dimensions="

# ─── 5. Verify simulation completed successfully ─────────────────────────────

if echo "$SIM_OUTPUT" | grep -q "Simulation complete."; then
    pass "Simulation completed successfully"
else
    fail "Simulation did not complete"
fi

# ─── 6. Tear down ─────────────────────────────────────────────────────────────

if [[ "$SKIP_STOP" != "true" ]]; then
    echo "[integration] Stopping backend stack..."
    bash "$SCRIPT_DIR/run_backend.sh" down
fi

# ─── Summary ──────────────────────────────────────────────────────────────────

echo ""
echo "Integration test results: $PASSED passed, $FAILED failed"
[[ "$FAILED" -eq 0 ]] && exit 0 || exit 1
