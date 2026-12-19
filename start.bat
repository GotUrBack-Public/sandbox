@echo off
rem Start Datalib on Windows: double-click this file or run start.bat --help
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 start.py %*
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo [datalib] Python 3.10 oder neuer wird benoetigt: https://www.python.org/downloads/
    pause
    exit /b 1
  )
  python start.py %*
)
if errorlevel 1 pause
