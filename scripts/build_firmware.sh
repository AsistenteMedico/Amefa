#!/usr/bin/env bash
# build_firmware.sh — Compile ESP32-CAM firmware with PlatformIO.
# Usage: bash scripts/build_firmware.sh [env]
# Default environment: esp32cam

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
FIRMWARE_DIR="$PROJECT_ROOT/esp32_firmware"
ENV="${1:-esp32cam}"

echo "[build_firmware] Building environment: $ENV"
echo "[build_firmware] Firmware dir: $FIRMWARE_DIR"

if ! command -v pio &>/dev/null; then
    echo "[ERROR] PlatformIO CLI (pio) not found."
    echo "        Install with: pip install platformio"
    exit 1
fi

cd "$FIRMWARE_DIR"
pio run -e "$ENV"

echo "[build_firmware] Build complete."
echo "[build_firmware] Binary: $FIRMWARE_DIR/.pio/build/$ENV/firmware.bin"
