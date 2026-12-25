@echo off
cd /d "%~dp0"
echo Start MySQL Server first. Edit db_config.json if username/password/port differ.
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>&1
  if errorlevel 1 (
    python -m venv .venv
  ) else (
    py -3 -m venv .venv
  )
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" setup_database.py
if errorlevel 1 goto fail
".venv\Scripts\python.exe" manage.py migrate
if errorlevel 1 goto fail
".venv\Scripts\python.exe" manage.py seed_demo
if errorlevel 1 goto fail
echo setup-complete > .setup-complete
echo Setup complete. Run start.bat to use the website.
exit /b 0
:fail
echo Setup failed. Check MySQL Server, database credentials and Python version.
pause
exit /b 1
