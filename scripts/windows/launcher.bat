@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
if exist "runtime\deploy.ps1" cd /d "runtime"
chcp 65001 >nul
powershell.exe -NoLogo -NoProfile -File ".\deploy.ps1" -Action __ACTION__
set "rc=%errorlevel%"
if not "%rc%"=="0" echo Operation failed. Keep this window and all existing files for diagnosis.
pause
exit /b %rc%
