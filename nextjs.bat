@echo off
REM Next.js dashboard (port 3000). Easiest: double-click start_nextjs.bat / stop_nextjs.bat.
REM   nextjs.bat start     builds once if there is no build yet, then serves http://localhost:3000
REM   nextjs.bat rebuild   builds again (after code changes), then serves
REM   nextjs.bat stop      stops it
REM The server (start_server.bat or start_test_server.bat) must run too.
setlocal
set "PY=%~dp0.venv\Scripts\python.exe"
if /i "%~1"=="stop" goto stop
if /i "%~1"=="start" goto start
if /i "%~1"=="rebuild" goto start
echo Use:  nextjs.bat start  ^|  nextjs.bat rebuild  ^|  nextjs.bat stop
exit /b 1

:start
netstat -ano | findstr /r /c:":3000 .*LISTENING" >nul && (
  echo.
  echo   Next.js is already running: http://localhost:3000
  echo   To stop it: stop_nextjs.bat
  echo.
  "%SystemRoot%\System32\timeout.exe" /t 10
  exit /b 0
)
title Next.js dashboard
cd /d "%~dp0clients"
set "NEED_BUILD="
if /i "%~1"=="rebuild" set "NEED_BUILD=1"
if not exist "%~dp0clients\nextjs-web\.next\BUILD_ID" set "NEED_BUILD=1"
if defined NEED_BUILD (
  echo Building Next.js, about 1 minute...
  call npm run build:next || (echo Next.js build failed & pause & exit /b 1)
)
"%PY%" "%~dp0server\tools\server_helper.py" links nextjs
start "" /b cmd /c ""%SystemRoot%\System32\timeout.exe" /t 4 >nul & start http://localhost:3000"
call npm run start -w nextjs-web
echo.
echo Next.js stopped. This window closes in 10 seconds.
"%SystemRoot%\System32\timeout.exe" /t 10 >nul
exit /b

:stop
set "FOUND="
for /f "tokens=5" %%p in ('netstat -ano ^| findstr /r /c:":3000 .*LISTENING"') do (
  set "FOUND=1"
  taskkill /PID %%p /F >nul 2>nul && echo Next.js stopped ^(process %%p^).
)
if not defined FOUND echo Next.js is not running.
"%SystemRoot%\System32\timeout.exe" /t 3 >nul
exit /b 0
