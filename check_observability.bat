@echo off
REM Usage: check_observability.bat [extra args]

setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
  .venv\Scripts\python.exe scripts\check_observability.py %*
) else (
  python scripts\check_observability.py %*
)
