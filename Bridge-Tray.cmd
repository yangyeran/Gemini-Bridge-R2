@echo off
setlocal
set "py=%LOCALAPPDATA%\GeminiBridge\install\venv\Scripts\pythonw.exe"
if not exist "%py%" (
  echo Install Gemini Bridge R3 first.
  pause
  exit /b 1
)
start "" "%py%" -I -B -X utf8 "%~dp0scripts\bridge_tray.py"
