@echo off
echo === Stopping old frontend ===
taskkill /F /IM node.exe >nul 2>&1
echo === Starting frontend ===
cd /d "%~dp0src\frontend"
call npm run dev
pause
