@echo off
cd /d "%~dp0.." || exit /b 1
if "%~1"=="" (echo Usage: scripts\restore_windows.bat backups\lifeos-YYYYMMDD-HHMMSS.sqlite3 & exit /b 1)
copy /Y "%~1" db.sqlite3
if errorlevel 1 exit /b 1
echo Database restored. Restart Life OS if it is running.
