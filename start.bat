@echo off
cd /d "%~dp0"
if not exist ".setup-complete" (
  call setup.bat
  if errorlevel 1 exit /b 1
)
echo Open http://127.0.0.1:8000/
echo Demo accounts are listed in README.md.
".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
pause
