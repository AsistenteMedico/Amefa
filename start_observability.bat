@echo off
REM AMEFA Observability Start - Launches Prometheus/Alertmanager/Grafana
REM Usage: start_observability.bat [up|down|restart|logs|check|upcheck] [production|staging]

setlocal enabledelayedexpansion
cd /d "%~dp0"

set "CMD=%1"
set "PROFILE=%2"
if "%CMD%"=="" set "CMD=upcheck"
if "%PROFILE%"=="" set "PROFILE=production"

if /I "%PROFILE%"=="production" goto profile_ok
if /I "%PROFILE%"=="staging" goto profile_ok

echo [ERROR] Invalid profile: %PROFILE%
echo Allowed profiles: production ^| staging
exit /b 1

:profile_ok
if /I "%CMD%"=="up" goto run
if /I "%CMD%"=="down" goto run
if /I "%CMD%"=="restart" goto run
if /I "%CMD%"=="logs" goto run
if /I "%CMD%"=="check" goto run
if /I "%CMD%"=="upcheck" goto run

echo [ERROR] Unknown command: %CMD%
echo Usage: start_observability.bat [up^|down^|restart^|logs^|check^|upcheck] [production^|staging]
exit /b 1

:run
echo.
echo ================================================================
echo   AMEFA Observability - command=%CMD% profile=%PROFILE%
echo ================================================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "& '.\start_observability.ps1' -Command '%CMD%' -Profile '%PROFILE%'"
