@echo off
setlocal

echo [WARN] scripts\build_android_apk.bat esta deprecado. Redirigiendo a scripts\build_android_app.bat...
call "%~dp0build_android_app.bat" %*
set "EXIT_CODE=%ERRORLEVEL%"

endlocal & exit /b %EXIT_CODE%
