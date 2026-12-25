@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run start.bat first.
  pause
  exit /b 1
)
echo Use an email address as username (the website logs in with email).
".venv\Scripts\python.exe" manage.py createsuperuser
pause
