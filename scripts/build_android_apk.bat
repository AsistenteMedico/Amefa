@echo off
REM ============================================================================
REM AMEFA - Build Android APK
REM ============================================================================
REM Script para compilar el APK de depuración de AMEFA Android Client
REM ============================================================================

setlocal enabledelayedexpansion

echo.
echo ============================================
echo AMEFA - Build Android APK
echo ============================================
echo.

REM Configuración
set "ANDROID_CLIENT_DIR=.\android_client"
set "GRADLE_WRAPPER=%ANDROID_CLIENT_DIR%\gradlew.bat"

REM Colores
set "ERROR_MSG=[ERROR]"
set "OK_MSG=[OK]"

REM ============================================================================
REM 1. Verificar que estamos en la raíz del proyecto
REM ============================================================================
echo Step 1: Verificando estructura del proyecto...
if not exist "%ANDROID_CLIENT_DIR%" (
    echo %ERROR_MSG% Directorio android_client no encontrado
    echo Debe ejecutar este script desde la raíz del proyecto AMEFA
    exit /b 1
)
echo %OK_MSG% Proyecto encontrado
echo.

REM ============================================================================
REM 2. Verificar Gradle Wrapper
REM ============================================================================
echo Step 2: Verificando Gradle Wrapper...
if not exist "%GRADLE_WRAPPER%" (
    echo %ERROR_MSG% Gradle wrapper no encontrado
    exit /b 1
)
echo %OK_MSG% Gradle wrapper disponible
echo.

REM ============================================================================
REM 3. Ejecutar compilación
REM ============================================================================
echo Step 3: Compilando APK de depuración...
echo Esto puede tomar algunos minutos...
echo.

cd "%ANDROID_CLIENT_DIR%"
call gradlew.bat assembleDebug

if %ERRORLEVEL% neq 0 (
    echo.
    echo %ERROR_MSG% La compilación falló
    exit /b 1
)

cd ..

echo.
echo %OK_MSG% APK compilado exitosamente
echo.

REM ============================================================================
REM 4. Información de salida
REM ============================================================================
echo ============================================
echo AMEFA - Build Completado
echo ============================================
echo.
echo APK ubicado en:
echo   .\android_client\app\build\outputs\apk\debug\app-debug.apk
echo.
echo Para renombrar a AMEFA APK:
echo   ren .\android_client\app\build\outputs\apk\debug\app-debug.apk amefa-android-debug.apk
echo.
echo Para instalar en dispositivo conectado:
echo   adb install -r .\android_client\app\build\outputs\apk\debug\app-debug.apk
echo.

endlocal
exit /b 0
