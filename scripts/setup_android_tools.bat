@echo off
setlocal

PowerShell -ExecutionPolicy Bypass -File "%~dp0build_android_apk.ps1" -PrepareOnly
set "EXIT_CODE=%ERRORLEVEL%"

endlocal & exit /b %EXIT_CODE%
