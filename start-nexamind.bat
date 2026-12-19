@echo off
REM Starts the NexaMind server (if not already running) and opens it as an app window.
cd /d "%~dp0"

curl -s -o nul http://127.0.0.1:8000/health
if errorlevel 1 (
  echo Starting NexaMind server...
  start "NexaMind Server" /min "%~dp0venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
  :wait
  timeout /t 2 /nobreak >nul
  curl -s -o nul http://127.0.0.1:8000/health
  if errorlevel 1 goto wait
)

set "CHROME=C:\Program Files\Google\Chrome\Application\chrome.exe"
set "EDGE=C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if exist "%CHROME%" (
  start "" "%CHROME%" --app=http://127.0.0.1:8000
) else if exist "%EDGE%" (
  start "" "%EDGE%" --app=http://127.0.0.1:8000
) else (
  start http://127.0.0.1:8000
)
