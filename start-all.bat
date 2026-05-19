@echo off
echo =============================
echo   Factory Energy System
echo =============================

echo.
echo [1/2] Starting backend (port 8000)...
taskkill /F /IM python.exe >nul 2>&1
del /F src\backend\collector.lock >nul 2>&1
start "Backend" cmd /c "cd /d %~dp0src\backend && uvicorn main:app --host 0.0.0.0 --port 8000 --reload"

echo [2/2] Starting frontend...
taskkill /F /IM node.exe >nul 2>&1
start "Frontend" cmd /c "cd /d %~dp0src\frontend && npm run dev"

echo.
echo Backend:  http://localhost:8000/docs
echo Frontend: http://localhost:5173
echo.
echo Close this window or press any key to stop all services...
pause >nul
taskkill /F /IM python.exe >nul 2>&1
taskkill /F /IM node.exe >nul 2>&1
del /F src\backend\collector.lock >nul 2>&1
