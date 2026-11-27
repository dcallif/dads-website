@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo Python was not found.
  echo You can still open index.html directly in a browser.
  echo.
  pause
  exit /b 1
)

echo.
echo   YourPersonalInformation concept preview
echo   http://localhost:4173
echo.
echo   Leave this window open while you browse.
echo   Press Ctrl+C to stop the preview.
echo.

start "" "http://localhost:4173/index.html"
python -m http.server 4173 --bind 127.0.0.1
