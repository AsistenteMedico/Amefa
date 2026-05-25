@echo off
REM Usage: smoke_test_backend.bat [extra args]

setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
  .venv\Scripts\python.exe scripts\smoke_test_backend.py %*
) else (
  python scripts\smoke_test_backend.py %*
)