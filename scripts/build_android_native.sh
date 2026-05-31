#!/bin/bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
ANDROID_APP_DIR="$PROJECT_ROOT/android_app"
ANDROID_PROJECT_DIR="$ANDROID_APP_DIR/android"
RELEASE_DIR="$PROJECT_ROOT/releases/android"
RELEASE_APK="$RELEASE_DIR/AMEFA-android_app-debug.apk"
PREPARE_ONLY="false"

if [ "${1:-}" = "--prepare-only" ]; then
    PREPARE_ONLY="true"
fi

echo ""
echo "============================================"
echo "AMEFA - Build android_app nativo (Capacitor APK)"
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

npm run lint

if [ ! -d "android" ]; then
    npx cap add android
fi

node ./scripts/prepare-capacitor-android.mjs
npm run native:sync

if [ "$PREPARE_ONLY" = "true" ]; then
    echo "[OK] Proyecto Android preparado y sincronizado"
    exit 0
fi

cd "$ANDROID_PROJECT_DIR"

if ! ./gradlew --no-daemon --refresh-dependencies assembleDebug; then
    find "$HOME/.gradle/caches" -maxdepth 1 -type d -name 'transforms-*' -exec rm -rf {} + 2>/dev/null || true
    ./gradlew --no-daemon --refresh-dependencies assembleDebug
fi

GRADLE_APK="$ANDROID_PROJECT_DIR/app/build/outputs/apk/debug/app-debug.apk"
if [ ! -f "$GRADLE_APK" ]; then
    echo "[ERROR] Gradle finalizo sin generar app-debug.apk"
    exit 1
fi

mkdir -p "$RELEASE_DIR"
cp "$GRADLE_APK" "$RELEASE_APK"

echo ""
echo "[OK] APK nativo compilado correctamente"
echo "Artefactos generados:"
echo "  $GRADLE_APK"
echo "  $RELEASE_APK"