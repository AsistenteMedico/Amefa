@echo off
REM stop_backend.bat - Boton de parada del backend en Windows.
REM Uso: doble clic para detener todos los servicios del backend.

setlocal
cd /d "%~dp0.."

call "%~dp0run_backend.bat" down
exit /b %ERRORLEVEL%
