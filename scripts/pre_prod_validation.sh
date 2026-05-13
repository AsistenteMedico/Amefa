#!/bin/bash
# Pre-Production Validation Script
# Valida que la release 04dac0e está lista para producción

set -e

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
LOG_FILE="pre_prod_validation_${TIMESTAMP}.log"

echo "========================================" | tee -a $LOG_FILE
echo "PRE-PRODUCTION VALIDATION: Release 04dac0e" | tee -a $LOG_FILE
echo "Date: $(date)" | tee -a $LOG_FILE
echo "========================================" | tee -a $LOG_FILE
echo "" | tee -a $LOG_FILE

# Color helpers
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

PASS=0
FAIL=0

log_pass() {
    echo -e "${GREEN}[PASS]${NC} $1" | tee -a $LOG_FILE
    ((PASS++))
}

log_fail() {
    echo -e "${RED}[FAIL]${NC} $1" | tee -a $LOG_FILE
    ((FAIL++))
}

log_info() {
    echo -e "${YELLOW}[INFO]${NC} $1" | tee -a $LOG_FILE
}

# === CHECK 1: Git Status ===
log_info "Checking git status..."
CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD)
if [ "$CURRENT_BRANCH" == "main" ]; then
    log_pass "Branch is main"
else
    log_fail "Branch is $CURRENT_BRANCH (expected main)"
fi

CURRENT_COMMIT=$(git rev-parse --short HEAD)
if [ "$CURRENT_COMMIT" == "fd0fcde" ]; then
    log_pass "HEAD commit is fd0fcde (validation script added)"
elif [ "$CURRENT_COMMIT" == "04dac0e" ]; then
    log_pass "HEAD commit is 04dac0e (performance optimization)"
else
    log_fail "HEAD commit is $CURRENT_COMMIT (expected fd0fcde or 04dac0e)"
fi

# === CHECK 2: Critical Files Exist ===
log_info "Checking critical files..."
CRITICAL_FILES=(
    "backend/Dockerfile"
    "backend/app/services/circuit_breaker_shared.py"
    "backend/app/services/llm_service.py"
    "android_client/build.gradle.kts"
    ".env.example"
    "PRODUCTION_DEPLOYMENT.md"
)

for file in "${CRITICAL_FILES[@]}"; do
    if [ -f "$file" ]; then
        log_pass "File exists: $file"
    else
        log_fail "File missing: $file"
    fi
done

# === CHECK 3: Docker ===
log_info "Checking Docker..."
if command -v docker &> /dev/null; then
    log_pass "Docker is installed"
    DOCKER_STATUS=$(docker ps > /dev/null 2>&1 && echo "running" || echo "not running")
    if [ "$DOCKER_STATUS" == "running" ]; then
        log_pass "Docker daemon is running"
    else
        log_fail "Docker daemon is not running"
    fi
else
    log_fail "Docker is not installed"
fi

# === CHECK 4: Backend Config ===
log_info "Checking backend configuration..."
if grep -q "AI_CIRCUIT_BREAKER_STATE_CACHE_SECONDS" .env.example; then
    log_pass ".env.example contains AI_CIRCUIT_BREAKER_STATE_CACHE_SECONDS"
else
    log_fail ".env.example missing AI_CIRCUIT_BREAKER_STATE_CACHE_SECONDS"
fi

if grep -q "STAGING.*ACTIVO\|STAGING.*default" .env.example; then
    log_pass ".env.example marks STAGING as default profile"
else
    log_fail ".env.example does not indicate STAGING as default"
fi

# === CHECK 5: Android Build ===
log_info "Checking Android build artifacts..."
if [ -f "android_client/app/build/outputs/apk/debug/app-debug.apk" ]; then
    log_pass "Android debug APK exists (from recent build)"
    APK_SIZE=$(du -h android_client/app/build/outputs/apk/debug/app-debug.apk | cut -f1)
    log_info "APK size: $APK_SIZE"
else
    log_fail "Android debug APK not found (expected after testDebugUnitTest assembleDebug)"
fi

# === CHECK 6: Documentation ===
log_info "Checking documentation..."
if grep -q "Perfiles fijos" TESTING.md; then
    log_pass "TESTING.md documents fixed profiles"
else
    log_fail "TESTING.md missing fixed profiles section"
fi

if grep -q "AI_CIRCUIT_BREAKER_STATE_CACHE_SECONDS" SETUP.md; then
    log_pass "SETUP.md documents cache TTL variable"
else
    log_fail "SETUP.md missing cache TTL documentation"
fi

if [ -f "PRODUCTION_DEPLOYMENT.md" ]; then
    log_pass "PRODUCTION_DEPLOYMENT.md created"
else
    log_fail "PRODUCTION_DEPLOYMENT.md not found"
fi

# === CHECK 7: Validation Scripts ===
log_info "Checking validation scripts..."
if [ -f "scripts/validate_pr_review.ps1" ]; then
    log_pass "PR review validation script exists"
else
    log_fail "PR review validation script missing"
fi

# === FINAL SUMMARY ===
echo "" | tee -a $LOG_FILE
echo "========================================" | tee -a $LOG_FILE
echo "PRE-PRODUCTION VALIDATION SUMMARY" | tee -a $LOG_FILE
echo "========================================" | tee -a $LOG_FILE
echo "Passed: $PASS" | tee -a $LOG_FILE
echo "Failed: $FAIL" | tee -a $LOG_FILE

if [ $FAIL -eq 0 ]; then
    echo -e "${GREEN}[SUCCESS] All pre-production checks passed!${NC}" | tee -a $LOG_FILE
    echo "Next steps:" | tee -a $LOG_FILE
    echo "  1. Review PRODUCTION_DEPLOYMENT.md" | tee -a $LOG_FILE
    echo "  2. Execute Fase 0 (Pre-Production Validation) in staging" | tee -a $LOG_FILE
    echo "  3. Confirm all smoke tests pass" | tee -a $LOG_FILE
    echo "  4. Proceed to Fase 1-2 (Rollback Plan + Comunicacion)" | tee -a $LOG_FILE
    exit 0
else
    echo -e "${RED}[FAILURE] Some checks failed. Review above for details.${NC}" | tee -a $LOG_FILE
    exit 1
fi
