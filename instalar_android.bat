@echo off
setlocal enabledelayedexpansion

title AMEFA Android Installer

set "PROJECT_ROOT=%~dp0"
if "%PROJECT_ROOT:~-1%"=="\" set "PROJECT_ROOT=%PROJECT_ROOT:~0,-1%"

set "BUILD_SCRIPT=%PROJECT_ROOT%\scripts\build_android_app.bat"
set "DIST_SOURCE=%PROJECT_ROOT%\android_app\dist"
set "RELEASE_DIR=%PROJECT_ROOT%\releases\android"
set "DIST_RELEASE=%RELEASE_DIR%\android_app-dist"
set "BUNDLE_RELEASE=%RELEASE_DIR%\AMEFA-android_app-dist.zip"

echo.
echo ============================================
echo AMEFA - Empaquetador Cliente Android/Web (Doble Clic)
echo ============================================
echo.

if not exist "%BUILD_SCRIPT%" (
    echo [ERROR] No se encontro scripts\build_android_app.bat
    echo Ejecuta este archivo desde la raiz del proyecto AMEFA.
    echo.
    pause
    exit /b 1
)

echo [1/3] Generando bundle android_app...
call "%BUILD_SCRIPT%"
if errorlevel 1 (
    echo.
    echo [ERROR] La compilacion del cliente fallo.
    echo Revisa los mensajes anteriores para ver el motivo.
    echo.
    pause
    exit /b 1
)

if not exist "%DIST_SOURCE%\index.html" (
    echo.
    echo [ERROR] No se encontro el bundle generado en:
    echo         %DIST_SOURCE%
    echo.
    pause
    exit /b 1
)

echo [2/3] Copiando bundle a carpeta de entrega...
if not exist "%RELEASE_DIR%" mkdir "%RELEASE_DIR%"

if exist "%DIST_RELEASE%" rmdir /S /Q "%DIST_RELEASE%"
mkdir "%DIST_RELEASE%" >nul 2>&1

xcopy /E /I /Y "%DIST_SOURCE%\*" "%DIST_RELEASE%\" >nul
if errorlevel 1 (
    echo [ERROR] No se pudo copiar el bundle a releases\android.
    echo.
    pause
    exit /b 1
)

if exist "%BUNDLE_RELEASE%" del /Q "%BUNDLE_RELEASE%" >nul 2>&1
powershell -NoProfile -Command "Compress-Archive -Path '%DIST_RELEASE%\*' -DestinationPath '%BUNDLE_RELEASE%' -Force"
if errorlevel 1 (
    echo [ERROR] No se pudo generar el ZIP de entrega en releases\android.
    echo.
    pause
    exit /b 1
)

for /f %%i in ('powershell -NoProfile -Command "(Get-Date).ToString(\"yyyyMMdd-HHmmss\")"') do set "STAMP=%%i"
if defined STAMP (
    powershell -NoProfile -Command "Compress-Archive -Path '%DIST_RELEASE%\*' -DestinationPath '%RELEASE_DIR%\AMEFA-android_app-dist-!STAMP!.zip' -Force" >nul
)

echo [3/3] Completado.
echo.
echo [OK] Cliente listo para distribuir:
echo      %BUNDLE_RELEASE%
echo.
echo Nota: este flujo genera el bundle web/PWA de android_app.
echo       El empaquetado APK nativo se configurara en una fase posterior.
echo.
echo Se abrira la carpeta de salida.
start "" explorer "%RELEASE_DIR%"

echo.
pause
exit /b 0
