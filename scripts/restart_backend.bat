@echo off
REM restart_backend.bat - Boton de reinicio del backend en Windows.
REM Uso: doble clic para aplicar cambios sin apagar manualmente servicio por servicio.

setlocal
cd /d "%~dp0.."

call "%~dp0run_backend.bat" restart
exit /b %ERRORLEVEL%
