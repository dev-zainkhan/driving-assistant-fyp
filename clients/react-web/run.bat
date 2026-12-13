@echo off
REM React dashboard: double-click. Needs Node.js 20 or newer (nodejs.org) and the server running.
REM Opens http://localhost:5173 (other devices on the Wi-Fi: http://<this laptop>:5173).
setlocal
cd /d "%~dp0.."
title React dashboard
where npm >nul 2>nul || (echo [ERROR] Install Node.js 20 LTS from https://nodejs.org, then double-click again. & pause & exit /b 1)
if not exist node_modules\vite (
  echo Installing the packages ^(once^)
  call npm install --no-audit --no-fund || (pause & exit /b 1)
)
start "" http://localhost:5173
call npm run dev -w react-web
endlocal
