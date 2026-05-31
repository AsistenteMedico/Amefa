#!/bin/bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
ANDROID_APP_DIR="$PROJECT_ROOT/android_app"
RELEASE_DIR="$PROJECT_ROOT/releases/android"
RELEASE_BUNDLE_DIR="$RELEASE_DIR/android_app-dist"
RELEASE_ARCHIVE="$RELEASE_DIR/AMEFA-android_app-dist.tar.gz"
PREPARE_ONLY="false"

if [ "${1:-}" = "--prepare-only" ]; then
    PREPARE_ONLY="true"
fi

echo ""
echo "============================================"
echo "AMEFA - Build android_app (web/PWA)"
echo "============================================"
echo ""

if [ ! -d "$ANDROID_APP_DIR" ]; then
    echo "[ERROR] Directorio android_app no encontrado"
    exit 1
fi

cd "$ANDROID_APP_DIR"

if [ -f "package-lock.json" ]; then
    npm ci
else
    npm install
fi

if [ "$PREPARE_ONLY" = "true" ]; then
    echo "[OK] Dependencias preparadas"
    exit 0
fi

npm run lint
npm run build

if [ ! -f "dist/index.html" ]; then
    echo "[ERROR] No se genero dist/index.html"
    exit 1
fi

mkdir -p "$RELEASE_DIR"
rm -rf "$RELEASE_BUNDLE_DIR"
mkdir -p "$RELEASE_BUNDLE_DIR"
cp -R dist/. "$RELEASE_BUNDLE_DIR/"
tar -czf "$RELEASE_ARCHIVE" -C "$RELEASE_BUNDLE_DIR" .

echo ""
echo "[OK] Cliente android_app compilado correctamente"
echo "Artefactos generados:"
echo "  $RELEASE_BUNDLE_DIR"
echo "  $RELEASE_ARCHIVE"