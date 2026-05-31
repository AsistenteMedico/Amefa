@echo off
setlocal

set "REPO_ROOT=%~dp0.."
cd /d "%REPO_ROOT%"

set "PYTHON_EXE=.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" (
  set "PYTHON_EXE=python"
)

echo Iniciando worker async de consultas con %PYTHON_EXE%
%PYTHON_EXE% -m backend.app.workers.consult_async_worker
