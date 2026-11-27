@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Creating the Python environment...
  python -m venv .venv
  if errorlevel 1 goto :python_missing
  .venv\Scripts\python.exe -m pip install --quiet --upgrade pip
  .venv\Scripts\python.exe -m pip install --quiet -r requirements.txt
  if errorlevel 1 goto :install_failed
)

.venv\Scripts\python.exe manage.py migrate --noinput
if errorlevel 1 goto :failed

echo.
echo   YourPersonalInformation - Django build
echo   http://127.0.0.1:8000
echo.
echo   Register at http://127.0.0.1:8000/register/
echo   Press Ctrl+C to stop.
echo.

start "" "http://127.0.0.1:8000/"
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
exit /b 0

:python_missing
echo.
echo Python was not found. Install Python 3.12 or newer and try again.
pause
exit /b 1

:install_failed
echo.
echo Installing requirements failed. Check the messages above.
pause
exit /b 1

:failed
echo.
echo Could not prepare the database. Check the messages above.
pause
exit /b 1
