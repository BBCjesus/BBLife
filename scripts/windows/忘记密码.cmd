@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\python.exe" (
  echo BBLife runtime is missing. Please obtain the complete package.
  pause
  exit /b 1
)
start "" powershell.exe -NoProfile -Sta -WindowStyle Hidden -ExecutionPolicy Bypass -File "%CD%\app\scripts\backup_windows.ps1" -PasswordReset
exit /b %errorlevel%
