@echo off
setlocal
cd /d "%~dp0.."
if defined BBLIFE_PYTHON goto launch
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv
  if errorlevel 1 exit /b 1
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 exit /b 1
)
set "BBLIFE_PYTHON=%CD%\.venv\Scripts\python.exe"
:launch
"%BBLIFE_PYTHON%" scripts\start_windows.py %*
exit /b %errorlevel%
