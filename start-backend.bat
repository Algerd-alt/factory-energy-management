@echo off
echo === Stopping old backend ===
taskkill /F /IM python.exe >nul 2>&1
del /F src\backend\collector.lock >nul 2>&1
echo === Starting backend (http://localhost:8000) ===
cd /d "%~dp0src\backend"
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
pause
