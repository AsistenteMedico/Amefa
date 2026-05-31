#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

PYTHON_EXE="${PYTHON_EXE:-}"
if [[ -z "${PYTHON_EXE}" ]]; then
  if [[ -x ".venv/bin/python" ]]; then
    PYTHON_EXE=".venv/bin/python"
  elif [[ -x ".venv/Scripts/python.exe" ]]; then
    PYTHON_EXE=".venv/Scripts/python.exe"
  else
    PYTHON_EXE="python"
  fi
fi

echo "Iniciando worker async de consultas con: ${PYTHON_EXE}"
"${PYTHON_EXE}" -m backend.app.workers.consult_async_worker
