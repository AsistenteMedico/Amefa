#!/bin/bash

################################################################################
# AMEFA - Build Android APK (Linux/macOS)
################################################################################
# Script para compilar el APK de depuración de AMEFA Android Client
################################################################################

set -e

# Colores
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m' # No Color

OK_MSG="${GREEN}[OK]${NC}"
ERROR_MSG="${RED}[ERROR]${NC}"

# Configuración
ANDROID_CLIENT_DIR="./android_client"
GRADLE_WRAPPER="$ANDROID_CLIENT_DIR/gradlew"

echo ""
echo "============================================"
echo "AMEFA - Build Android APK"
echo "============================================"
echo ""

################################################################################
# 1. Verificar estructura
################################################################################
echo "Step 1: Verificando estructura del proyecto..."
if [ ! -d "$ANDROID_CLIENT_DIR" ]; then
    echo -e "${ERROR_MSG} Directorio android_client no encontrado"
    echo "Debe ejecutar este script desde la raíz del proyecto AMEFA"
    exit 1
fi
echo -e "${OK_MSG} Proyecto encontrado"
echo ""

################################################################################
# 2. Verificar Gradle Wrapper
################################################################################
echo "Step 2: Verificando Gradle Wrapper..."
if [ ! -f "$GRADLE_WRAPPER" ]; then
    echo -e "${ERROR_MSG} Gradle wrapper no encontrado"
    exit 1
fi
chmod +x "$GRADLE_WRAPPER"
echo -e "${OK_MSG} Gradle wrapper disponible"
echo ""

################################################################################
# 3. Compilar APK
################################################################################
echo "Step 3: Compilando APK de depuración..."
echo "Esto puede tomar algunos minutos..."
echo ""

cd "$ANDROID_CLIENT_DIR"
./gradlew assembleDebug

if [ $? -ne 0 ]; then
    echo ""
    echo -e "${ERROR_MSG} La compilación falló"
    exit 1
fi

cd ..

echo ""
echo -e "${OK_MSG} APK compilado exitosamente"
echo ""

################################################################################
# 4. Información de salida
################################################################################
echo "============================================"
echo "AMEFA - Build Completado"
echo "============================================"
echo ""
echo "APK ubicado en:"
echo "  ./android_client/app/build/outputs/apk/debug/app-debug.apk"
echo ""
echo "Para renombrar a AMEFA APK:"
echo "  mv ./android_client/app/build/outputs/apk/debug/app-debug.apk ./releases/android/amefa-android-debug.apk"
echo ""
echo "Para instalar en dispositivo conectado:"
echo "  adb install -r ./android_client/app/build/outputs/apk/debug/app-debug.apk"
echo ""

exit 0
