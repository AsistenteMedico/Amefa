@echo off
REM view_logs.bat - Boton para ver logs del backend en tiempo real.
REM Uso: doble clic para diagnosticar errores de arranque o conexion.
REM Para salir de la vista de logs, presiona Ctrl + C.

setlocal
cd /d "%~dp0.."

call "%~dp0run_backend.bat" logs
exit /b %ERRORLEVEL%
