#!/bin/bash

################################################################################
# AMEFA - Android Tools Setup Script (Linux/macOS)
################################################################################
# Configura y valida las herramientas de Android SDK necesarias para compilar
# el cliente Android de AMEFA.
################################################################################

set -e

# Colores
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

ERROR_MSG="${RED}[ERROR]${NC}"
WARN_MSG="${YELLOW}[WARN]${NC}"
OK_MSG="${GREEN}[OK]${NC}"

# Configuración
ANDROID_SDK_ROOT="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}"

echo "Android SDK Root: $ANDROID_SDK_ROOT"

echo ""
echo "============================================"
echo "AMEFA - Android Tools Setup"
echo "============================================"
echo ""

################################################################################
# 1. Verificar Java
################################################################################
echo "Step 1: Verificando Java..."
if ! command -v java &> /dev/null; then
    echo -e "${ERROR_MSG} Java no está instalado"
    echo "Solución: Instalar JDK 17 de Eclipse Adoptium"
    echo "  https://adoptium.net/"
    exit 1
fi
java -version
echo -e "${OK_MSG} Java verificado"
echo ""

################################################################################
# 2. Verificar Android SDK
################################################################################
echo "Step 2: Buscando Android SDK..."
if [ -d "$ANDROID_SDK_ROOT" ]; then
    echo -e "${OK_MSG} Android SDK encontrado: $ANDROID_SDK_ROOT"
else
    echo -e "${WARN_MSG} Android SDK no encontrado en: $ANDROID_SDK_ROOT"
    echo "Continuando - sdkmanager será buscado en PATH"
fi
echo ""

################################################################################
# 3. Verificar herramientas de comando
################################################################################
echo "Step 3: Verificando sdkmanager en PATH..."
if command -v sdkmanager &> /dev/null; then
    echo -e "${OK_MSG} sdkmanager encontrado en PATH"
    SDKMANAGER_PATH=$(command -v sdkmanager)
    echo "Ubicación: $SDKMANAGER_PATH"
else
    echo -e "${ERROR_MSG} sdkmanager no encontrado en PATH"
    echo ""
    echo "Solución: Asegurate de que Android SDK esté instalado y sdkmanager esté en PATH"
    echo "  1. Descarga Android SDK Command-line Tools desde:"
    echo "     https://developer.android.com/studio/command-line"
    echo "  2. Extrae en una carpeta (ej: ~/Android/Sdk)"
    echo "  3. Agrega la carpeta bin a tu PATH"
    echo "     Ej: export PATH=~/Android/Sdk/cmdline-tools/latest/bin:\$PATH"
    echo "  4. Vuelve a ejecutar este script"
    exit 1
fi
echo ""

################################################################################
# 4. Aceptar licencias
################################################################################
echo "Step 4: Aceptando licencias de Android SDK..."
mkdir -p "$ANDROID_SDK_ROOT/licenses"

# Aceptar licencias principales
echo "24333f8a63b6825ea9c5514f83c2829b004d1fee" > "$ANDROID_SDK_ROOT/licenses/android-sdk-license"
echo "8403e7f9c30897f9c55f8358d9c1e47e2b33a3de" > "$ANDROID_SDK_ROOT/licenses/android-sdk-preview-license"
echo "33b6a2b64607e8c07ff3eca0c4da88c2b7a27214a" > "$ANDROID_SDK_ROOT/licenses/google-android-media-license"

echo -e "${OK_MSG} Licencias aceptadas"
echo ""

################################################################################
# 5. Instalar componentes necesarios
################################################################################
echo "Step 5: Instalando componentes de Android SDK..."

# Platform Tools
echo "  - Instalando platform-tools..."
"$ANDROID_CMDLINE_TOOLS/bin/sdkmanager" "platform-tools" 2>/dev/null || true
if [ -d "$ANDROID_SDK_ROOT/platform-tools" ]; then
    echo "    ${OK_MSG} platform-tools instalado"
else
    echo "    ${WARN_MSG} No se pudo instalar platform-tools"
fi

# API 34
echo "  - Instalando Android API 34..."
"$ANDROID_CMDLINE_TOOLS/bin/sdkmanager" "platforms;android-34" 2>/dev/null || true
if [ -d "$ANDROID_SDK_ROOT/platforms/android-34" ]; then
    echo "    ${OK_MSG} Android API 34 instalado"
else
    echo "    ${WARN_MSG} No se pudo instalar Android API 34"
fi

# Build tools
echo "  - Instalando build-tools..."
"$ANDROID_CMDLINE_TOOLS/bin/sdkmanager" "build-tools;34.0.0" 2>/dev/null || true
if [ -d "$ANDROID_SDK_ROOT/build-tools" ]; then
    echo "    ${OK_MSG} build-tools instalado"
else
    echo "    ${WARN_MSG} No se pudo instalar build-tools"
fi

# Emulator (opcional)
echo "  - Instalando emulator (opcional)..."
"$ANDROID_CMDLINE_TOOLS/bin/sdkmanager" "emulator" 2>/dev/null || true
if [ -d "$ANDROID_SDK_ROOT/emulator" ]; then
    echo "    ${OK_MSG} Emulator instalado"
else
    echo "    ${WARN_MSG} No se pudo instalar emulator"
fi

echo ""

################################################################################
# 6. Configurar variables de entorno
################################################################################
echo "Step 6: Configurando variables de entorno..."

export ANDROID_SDK_ROOT
export ANDROID_HOME="$ANDROID_SDK_ROOT"

# Agregar a PATH
if [[ ":$PATH:" != *":$ANDROID_SDK_ROOT/platform-tools:"* ]]; then
    export PATH="$ANDROID_SDK_ROOT/platform-tools:$PATH"
fi

echo -e "${OK_MSG} Variables de entorno configuradas"
echo ""

################################################################################
# 7. Verificación final
################################################################################
echo "Step 7: Verificación final..."

if command -v adb &> /dev/null; then
    echo -e "${OK_MSG} adb disponible"
    adb version | head -n 1
else
    echo -e "${WARN_MSG} adb no disponible - agrega $ANDROID_SDK_ROOT/platform-tools a tu PATH"
fi

echo ""
echo "============================================"
echo "AMEFA - Android Setup COMPLETADO"
echo "============================================"
echo ""
echo "Siguiente paso: Compilar el cliente principal android_app"
echo "  cd android_app"
echo "  npm install"
echo "  npm run build"
echo ""

exit 0
