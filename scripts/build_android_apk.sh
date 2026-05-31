#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ ! -f "$SCRIPT_DIR/build_android_app.sh" ]; then
    echo "[ERROR] No se encontro scripts/build_android_app.sh."
    exit 1
fi

echo "[WARN] scripts/build_android_apk.sh esta deprecado. Redirigiendo a scripts/build_android_app.sh..."
exec "$SCRIPT_DIR/build_android_app.sh" "$@"
