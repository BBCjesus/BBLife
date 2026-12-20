@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\python.exe" (
  echo BBLife runtime is missing. Please obtain the complete package.
  pause
  exit /b 1
)
"runtime\python.exe" -B "app\scripts\control_local.py" --restart %*
set "result=%errorlevel%"
if not "%result%"=="0" pause
exit /b %result%
