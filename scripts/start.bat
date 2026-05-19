@echo off
REM ===============================================================
REM  AMEFA Start - start, stop, restart or tail backend logs
REM
REM  Open this file with DOUBLE CLICK to:
REM  - start the backend
REM  - see logs in real time
REM  - stop the system
REM ===============================================================

setlocal enabledelayedexpansion
cd /d "%~dp0.."

set "CMD=%1"
if "%CMD%"=="" set "CMD=up"

if /I "%CMD%"=="up" (
    echo.
    echo ===============================================================
    echo   AMEFA Backend - Starting...
    echo ===============================================================
    echo.
    powershell -NoProfile -ExecutionPolicy Bypass -File ".\start.ps1" -Command up
) else if /I "%CMD%"=="down" (
    echo.
    echo ===============================================================
    echo   AMEFA Backend - Stopping...
    echo ===============================================================
    echo.
    powershell -NoProfile -ExecutionPolicy Bypass -File ".\start.ps1" -Command down
) else if /I "%CMD%"=="restart" (
    echo.
    echo ===============================================================
    echo   AMEFA Backend - Restarting...
    echo ===============================================================
    echo.
    powershell -NoProfile -ExecutionPolicy Bypass -File ".\start.ps1" -Command restart
) else if /I "%CMD%"=="logs" (
    echo.
    echo ===============================================================
    echo   AMEFA Backend - Logs ^(press Ctrl+C to exit^)
    echo ===============================================================
    echo.
    powershell -NoProfile -ExecutionPolicy Bypass -File ".\start.ps1" -Command logs
) else (
    echo [ERROR] Unknown command: %CMD%
    echo.
    echo Usage: start.bat [COMMAND]
    echo.
    echo Available commands:
    echo   ^(no command^) - Start the backend ^(default^)
    echo   down           - Stop the backend
    echo   restart        - Restart the backend
    echo   logs           - Show logs in real time
    echo.
    pause
    exit /b 1
)
