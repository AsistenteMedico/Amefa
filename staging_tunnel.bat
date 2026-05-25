@echo off
REM Usage: staging_tunnel.bat [start|status|stop] [extra args]

setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
  .venv\Scripts\python.exe scripts\staging_tunnel.py %*
) else (
  python scripts\staging_tunnel.py %*
)