@echo off
REM ════════════════════════════════════════════════════════════════
REM  AMEFA Setup - Instalación automática (Doble clic)
REM  
REM  Simplemente abre este archivo con DOBLE CLIC para instalar:
REM  - Python 3.9+, Docker Desktop, Git Bash, Java 17
REM  - Entorno virtual (.venv) y archivo de configuración (.env)
REM ════════════════════════════════════════════════════════════════

setlocal enabledelayedexpansion
cd /d "%~dp0.."

echo.
echo ════════════════════════════════════════════════════════════════
echo   🚀 AMEFA - Instalación Automática
echo ════════════════════════════════════════════════════════════════
echo.
echo Espera mientras se instala todo automáticamente...
echo.

powershell -NoProfile -ExecutionPolicy Bypass -Command "& '.\setup.ps1'"

if errorlevel 1 (
    echo.
    echo ❌ Error durante la instalación.
    echo.
    echo Si hay errores arriba, intenta:
    echo   1) Cierra Docker Desktop si está abierto
    echo   2) Reinicia tu PC
    echo   3) Ejecuta setup.bat nuevamente
    echo.
    pause
    exit /b 1
)

echo.
echo ✅ ¡Instalación completada exitosamente!
echo.
echo Siguiente paso: Abre "start.bat" para arrancar el backend.
echo.
pause
