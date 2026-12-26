@echo off
setlocal
cd /d "%~dp0"
set "RUNNER=%~dp0.venv\Scripts\python.exe"
if not exist "%RUNNER%" set "RUNNER=%LOCALAPPDATA%\VaishnaviRetail\agent-venv\Scripts\python.exe"
if not exist "%RUNNER%" (
  echo Create the Python environment using the instructions in README.md first.
  pause
  exit /b 1
)
"%RUNNER%" launch.py
if errorlevel 1 pause
