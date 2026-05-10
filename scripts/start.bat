@echo off
REM ════════════════════════════════════════════════════════════════
REM  AMEFA Start - Inicia/detiene/reinicia el backend (Doble clic)
REM  
REM  Simplemente abre este archivo con DOBLE CLIC para:
REM  - Iniciar el backend
REM  - Ver logs en tiempo real
REM  - Detener el sistema
REM ════════════════════════════════════════════════════════════════

setlocal enabledelayedexpansion
cd /d "%~dp0.."

set "CMD=%1"
if "%CMD%"=="" set "CMD=up"

if /I "%CMD%"=="up" (
    echo.
    echo ════════════════════════════════════════════════════════════════
    echo   🚀 AMEFA Backend - Iniciando...
    echo ════════════════════════════════════════════════════════════════
    echo.
    powershell -NoProfile -ExecutionPolicy Bypass -Command "& '.\start.ps1' -Command 'up'"
) else if /I "%CMD%"=="down" (
    echo.
    echo ════════════════════════════════════════════════════════════════
    echo   ⏹️  AMEFA Backend - Deteniendo...
    echo ════════════════════════════════════════════════════════════════
    echo.
    powershell -NoProfile -ExecutionPolicy Bypass -Command "& '.\start.ps1' -Command 'down'"
) else if /I "%CMD%"=="restart" (
    echo.
    echo ════════════════════════════════════════════════════════════════
    echo   🔄 AMEFA Backend - Reiniciando...
    echo ════════════════════════════════════════════════════════════════
    echo.
    powershell -NoProfile -ExecutionPolicy Bypass -Command "& '.\start.ps1' -Command 'restart'"
) else if /I "%CMD%"=="logs" (
    echo.
    echo ════════════════════════════════════════════════════════════════
    echo   📋 AMEFA Backend - Logs (Presiona Ctrl+C para salir)
    echo ════════════════════════════════════════════════════════════════
    echo.
    powershell -NoProfile -ExecutionPolicy Bypass -Command "& '.\start.ps1' -Command 'logs'"
) else (
    echo ❌ Comando desconocido: %CMD%
    echo.
    echo Uso: start.bat [COMANDO]
    echo.
    echo Comandos disponibles:
    echo   (sin comando) - Inicia el backend ^(default^)
    echo   down         - Detiene el backend
    echo   restart      - Reinicia el backend
    echo   logs         - Muestra logs en tiempo real
    echo.
    pause
    exit /b 1
)
