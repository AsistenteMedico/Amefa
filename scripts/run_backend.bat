@echo off
REM run_backend.bat - Lanzador sencillo del backend para Windows.
REM
REM Que hace:
REM 1) Detecta Bash automaticamente (Git Bash o bash en PATH).
REM 2) Llama a scripts/run_backend.sh con la accion pedida.
REM 3) Muestra error claro si no encuentra Bash.
REM
REM Uso rapido:
REM   .\scripts\run_backend.bat           -> inicia backend (up)
REM   .\scripts\run_backend.bat up        -> inicia backend
REM   .\scripts\run_backend.bat down      -> detiene backend
REM   .\scripts\run_backend.bat logs      -> muestra logs en vivo
REM   .\scripts\run_backend.bat restart   -> reinicia backend

setlocal
cd /d "%~dp0.."

set "CMD=%~1"
if "%CMD%"=="" set "CMD=up"

set "BASH_EXE="
REM Prefer Git Bash on Windows to avoid WSL bash without Docker integration.
if exist "C:\Program Files\Git\bin\bash.exe" (
    set "BASH_EXE=C:\Program Files\Git\bin\bash.exe"
) else (
    where bash >nul 2>&1
    if not errorlevel 1 (
        set "BASH_EXE=bash"
    )
)

if "%BASH_EXE%"=="" (
    echo ERROR: No se encontro Bash en el sistema.
    echo.
    echo Instala Git for Windows (incluye Git Bash):
    echo https://git-scm.com/download/win
    echo.
    echo Luego vuelve a ejecutar este archivo.
    pause
    exit /b 1
)

echo Ejecutando backend: %CMD%
"%BASH_EXE%" scripts/run_backend.sh %CMD%
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo El comando termino con error: %EXIT_CODE%
)

exit /b %EXIT_CODE%
