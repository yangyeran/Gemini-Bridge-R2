@echo off
setlocal
chcp 65001 >nul
if not exist "%~dp0.venv\Scripts\python.exe" (
  echo Run this check from the prepared Gemini-Bridge project folder.
  if not "%~1"=="--verify" pause
  exit /b 1
)
"%~dp0.venv\Scripts\python.exe" -I -X utf8 "%~dp0scripts\offline_check.py"
set "rc=%errorlevel%"
if not "%~1"=="--verify" pause
exit /b %rc%
