@echo off
REM Next.js dashboard: double-click. Needs Node.js 20 or newer (nodejs.org) and the server running.
REM Opens http://localhost:3000 (other devices on the Wi-Fi: http://<this laptop>:3000).
REM run.bat rebuild   build again after the code changed
setlocal
cd /d "%~dp0.."
title Next.js dashboard
where npm >nul 2>nul || (echo [ERROR] Install Node.js 20 LTS from https://nodejs.org, then double-click again. & pause & exit /b 1)
if not exist node_modules\next (
  echo Installing the packages ^(once^)
  call npm install --no-audit --no-fund || (pause & exit /b 1)
)
if /i "%~1"=="rebuild" if exist nextjs-web\.next rmdir /s /q nextjs-web\.next
if not exist nextjs-web\.next\BUILD_ID (
  echo Building ^(about a minute, once^)
  call npm run build -w nextjs-web || (pause & exit /b 1)
)
start "" http://localhost:3000
call npm run start -w nextjs-web
endlocal
