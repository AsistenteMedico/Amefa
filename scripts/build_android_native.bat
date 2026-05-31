@echo off
setlocal

PowerShell -ExecutionPolicy Bypass -File "%~dp0build_android_native.ps1" %*
exit /b %ERRORLEVEL%