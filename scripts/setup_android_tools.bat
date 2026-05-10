@echo off
REM ============================================================================
REM AMEFA - Android Tools Setup Script
REM ============================================================================
REM Configura y valida las herramientas de Android SDK necesarias para compilar
REM el cliente Android de AMEFA.
REM ============================================================================

setlocal enabledelayedexpansion

echo.
echo ============================================
echo AMEFA - Android Tools Setup
echo ============================================
echo.

REM Configuración
set "GRADLE_VERSION=8.5"

REM Detectar ANDROID_SDK_ROOT de variables de entorno
if defined ANDROID_HOME (
    set "ANDROID_SDK_ROOT=%ANDROID_HOME%"
) else if defined ANDROID_SDK_ROOT (
    REM Ya está definido
) else (
    set "ANDROID_SDK_ROOT=%USERPROFILE%\Android\Sdk"
)

REM Colores (usando findstr para simular colores en batch)
set "ERROR_MSG=[ERROR]"
set "WARN_MSG=[WARN]"
set "OK_MSG=[OK]"

REM ============================================================================
REM 1. Verificar Java
REM ============================================================================
echo.
echo Step 1: Verificando Java...
java -version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo %ERROR_MSG% Java no está instalado o no está en PATH
    echo Solución: Instalar JDK 17 de Eclipse Adoptium
    echo   https://adoptium.net/
    exit /b 1
)
java -version
echo %OK_MSG% Java verificado
echo.

REM ============================================================================
REM 2. Verificar Android SDK
REM ============================================================================
echo Step 2: Verificando Android SDK...
if not exist "%ANDROID_SDK_ROOT%" (
    echo %ERROR_MSG% Android SDK no encontrado en: %ANDROID_SDK_ROOT%
    echo Solución: Descargar e instalar Android SDK Command-line Tools desde:
    echo   https://developer.android.com/studio/command-line
    exit /b 1
)
echo %OK_MSG% Android SDK encontrado: %ANDROID_SDK_ROOT%
echo.

REM ============================================================================
REM 3. Verificar herramientas de comando
REM ============================================================================
echo Step 3: Verificando herramientas de comando...

REM Buscar sdkmanager en PATH
where sdkmanager >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo %OK_MSG% sdkmanager encontrado en PATH
    for /f "delims=" %%i in ('where sdkmanager') do set "SDKMANAGER_PATH=%%i"
    echo Ubicación: !SDKMANAGER_PATH!
) else (
    echo %ERROR_MSG% sdkmanager no encontrado en PATH
    echo.
    echo Solución: Asegurate de que Android SDK esté instalado y sdkmanager esté en PATH
    echo   1. Descarga Android SDK Command-line Tools desde:
    echo      https://developer.android.com/studio/command-line
    echo   2. Extrae en una carpeta (ej: C:\android-sdk)
    echo   3. Agrega la carpeta bin a tu PATH de sistema
    echo      Ej: C:\android-sdk\cmdline-tools\latest\bin
    echo   4. Reabre PowerShell/CMD y vuelve a ejecutar este script
    exit /b 1
)
echo.

REM ============================================================================
REM 4. Aceptar licencias de Android SDK
REM ============================================================================
echo Step 4: Aceptando licencias de Android SDK...

echo y | sdkmanager --licenses >nul 2>&1
echo %OK_MSG% Licencias procesadas
echo.

REM ============================================================================
REM 5. Instalar componentes necesarios
REM ============================================================================
echo Step 5: Instalando componentes de Android SDK...

REM Platform Tools
echo   - Instalando platform-tools...
sdkmanager "platform-tools" >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo     %OK_MSG% platform-tools instalado
) else (
    echo     %WARN_MSG% No se pudo instalar platform-tools
)

REM API 34 (Target version)
echo   - Instalando Android API 34...
sdkmanager "platforms;android-34" >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo     %OK_MSG% Android API 34 instalado
) else (
    echo     %WARN_MSG% No se pudo instalar Android API 34
)

REM Build tools
echo   - Instalando build-tools...
sdkmanager "build-tools;34.0.0" >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo     %OK_MSG% build-tools instalado
) else (
    echo     %WARN_MSG% No se pudo instalar build-tools
)

REM Emulator (opcional)
echo   - Instalando emulator (opcional)...
sdkmanager "emulator" >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo     %OK_MSG% Emulator instalado
) else (
    echo     %WARN_MSG% No se pudo instalar emulator
)

echo.

REM ============================================================================
REM 6. Configurar variables de entorno
REM ============================================================================
echo Step 6: Configurando variables de entorno...

setx ANDROID_SDK_ROOT "%ANDROID_SDK_ROOT%"
setx ANDROID_HOME "%ANDROID_SDK_ROOT%"

REM Agregar platform-tools a PATH si no está
echo %PATH% | findstr /I /C:"android" >nul
if %ERRORLEVEL% neq 0 (
    set "PATH=%ANDROID_SDK_ROOT%\platform-tools;%PATH%"
    setx PATH "%PATH%"
)

echo %OK_MSG% Variables de entorno configuradas
echo.

REM ============================================================================
REM 7. Verificación final
REM ============================================================================
echo Step 7: Verificación final...

REM Verificar adb
adb version >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo %OK_MSG% adb disponible
    adb version | findstr /C:"Android Debug Bridge"
) else (
    echo %WARN_MSG% adb no disponible - cierra y reabre la terminal
)

echo.
echo ============================================
echo AMEFA - Android Setup COMPLETADO
echo ============================================
echo.
echo Siguiente paso: Compilar APK de AMEFA
echo   cd android_client
echo   ./gradlew assembleDebug
echo.

endlocal
exit /b 0
