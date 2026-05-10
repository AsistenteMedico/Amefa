@echo off
setlocal enabledelayedexpansion

title AMEFA Android Installer

set "PROJECT_ROOT=%~dp0"
if "%PROJECT_ROOT:~-1%"=="\" set "PROJECT_ROOT=%PROJECT_ROOT:~0,-1%"

set "BUILD_SCRIPT=%PROJECT_ROOT%\scripts\build_android_apk.bat"
set "APK_SOURCE=%PROJECT_ROOT%\android_client\app\build\outputs\apk\debug\app-debug.apk"
set "RELEASE_DIR=%PROJECT_ROOT%\releases\android"
set "APK_RELEASE=%RELEASE_DIR%\AMEFA-android-debug.apk"

echo.
echo ============================================
echo AMEFA - Instalador Android (Doble Clic)
echo ============================================
echo.

if not exist "%BUILD_SCRIPT%" (
    echo [ERROR] No se encontro scripts\build_android_apk.bat
    echo Ejecuta este archivo desde la raiz del proyecto AMEFA.
    echo.
    pause
    exit /b 1
)

echo [1/3] Generando APK Android...
call "%BUILD_SCRIPT%"
if errorlevel 1 (
    echo.
    echo [ERROR] La compilacion del APK fallo.
    echo Revisa los mensajes anteriores para ver el motivo.
    echo.
    pause
    exit /b 1
)

if not exist "%APK_SOURCE%" (
    echo.
    echo [ERROR] No se encontro el APK generado en:
    echo         %APK_SOURCE%
    echo.
    pause
    exit /b 1
)

echo [2/3] Copiando APK a carpeta de entrega...
if not exist "%RELEASE_DIR%" mkdir "%RELEASE_DIR%"

copy /Y "%APK_SOURCE%" "%APK_RELEASE%" >nul
if errorlevel 1 (
    echo [ERROR] No se pudo copiar el APK a releases\android.
    echo.
    pause
    exit /b 1
)

for /f %%i in ('powershell -NoProfile -Command "(Get-Date).ToString(\"yyyyMMdd-HHmmss\")"') do set "STAMP=%%i"
if defined STAMP (
    copy /Y "%APK_SOURCE%" "%RELEASE_DIR%\AMEFA-android-debug-!STAMP!.apk" >nul
)

echo [3/3] Completado.
echo.
echo [OK] APK listo para instalar en Android:
echo      %APK_RELEASE%
echo.
echo Se abrira la carpeta de salida.
start "" explorer "%RELEASE_DIR%"

echo.
pause
exit /b 0
