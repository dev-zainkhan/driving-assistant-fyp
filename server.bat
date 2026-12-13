@echo off
REM Driving Assistant server (port 8000). Easiest: double-click start_server.bat / start_test_server.bat / stop_server.bat.
REM   server.bat          shows a menu (type 1, 2 or 3, then Enter)
REM   server.bat normal   real server: phones send their camera frames (shows the phone links)
REM   server.bat test     test server: the videos chosen on /camera (backup videos by default) play as the 4 cameras
REM   server.bat stop     stops the server on port 8000
setlocal
REM No __pycache__ folders next to the code (asked 2026-12-13).
set "PYTHONDONTWRITEBYTECODE=1"
set "PY=%~dp0.venv\Scripts\python.exe"
set "HELPER=%~dp0server\tools\server_helper.py"
set "MODE=%~1"
if not "%MODE%"=="" goto chosen
echo.
echo   1 = Normal server  (phones send camera frames)
echo   2 = Test server    (videos play as the cameras)
echo   3 = Stop server
echo.
set /p "PICK=Type 1, 2 or 3 and press Enter: "
if "%PICK%"=="1" set "MODE=normal"
if "%PICK%"=="2" set "MODE=test"
if "%PICK%"=="3" set "MODE=stop"
if "%MODE%"=="" (echo Nothing chosen. & "%SystemRoot%\System32\timeout.exe" /t 3 >nul & exit /b 1)

:chosen
if /i "%MODE%"=="stop" goto stop
if /i "%MODE%"=="normal" goto start
if /i "%MODE%"=="test" goto start
echo Unknown option "%MODE%". Use:  server.bat normal  ^|  server.bat test  ^|  server.bat stop
exit /b 1

:start
netstat -ano | findstr /r /c:":8000 .*LISTENING" >nul || goto run
echo.
echo   A server is already running on port 8000.
set "ANS="
set /p "ANS=Stop it and start the %MODE% server? Type y and press Enter: "
if /i not "%ANS%"=="y" exit /b 1
call :kill
"%SystemRoot%\System32\timeout.exe" /t 2 >nul

:run
title Driving Assistant server (%MODE%)
"%PY%" "%HELPER%" links %MODE%
REM the start-up logs push the links away: print them again when the server is ready
start "" /b "%PY%" "%HELPER%" announce %MODE%
if /i "%MODE%"=="test" start "" /b "%PY%" "%HELPER%" test-videos
cd /d "%~dp0server"
"%PY%" -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --ws-per-message-deflate false
echo.
echo Server stopped. This window closes in 10 seconds.
"%SystemRoot%\System32\timeout.exe" /t 10 >nul
exit /b

:stop
call :kill
"%SystemRoot%\System32\timeout.exe" /t 3 >nul
exit /b 0

:kill
set "FOUND="
for /f "tokens=5" %%p in ('netstat -ano ^| findstr /r /c:":8000 .*LISTENING"') do (
  set "FOUND=1"
  taskkill /PID %%p /F >nul 2>nul && echo Server stopped ^(process %%p^).
)
if not defined FOUND echo No server is running on port 8000.
exit /b 0
