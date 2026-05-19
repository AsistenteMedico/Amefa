@echo off
REM ===============================================================
REM  AMEFA Setup - Automatic installation (double click)
REM
REM  Open this file with DOUBLE CLICK to install:
REM  - Python 3.9+, Docker Desktop, Git Bash, Java 17
REM  - Virtual environment (.venv) and configuration file (.env)
REM ===============================================================

setlocal enabledelayedexpansion
cd /d "%~dp0.."

echo.
echo ===============================================================
echo   AMEFA - Automatic Setup
echo ===============================================================
echo.
echo Please wait while everything is installed automatically...
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File ".\setup.ps1"

if errorlevel 1 (
    echo.
    echo [ERROR] Installation failed.
    echo.
    echo If you saw errors above, try this:
    echo   - Close Docker Desktop if it is open
    echo   - Restart your PC
    echo   - Run setup.bat again
    echo.
    pause
    exit /b 1
)

echo.
echo [OK] Installation completed successfully.
echo.
echo Next step: Open "start.bat" to start the backend.
echo.
pause
