@echo off
REM Starts the Driving Assistant server on all network interfaces, port 8000.
REM   run_server.bat         plain http on port 8000 (default)
REM   run_server.bat https   HTTPS on port 8443 with the self-signed certificate from
REM                          server\tools\make_cert.py (phones send motion sensors only over HTTPS)
cd /d "%~dp0server"
if /i "%~1"=="https" goto https
"%~dp0.venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --ws-per-message-deflate false
goto :eof

:https
if not exist "data\certs\cert.pem" "%~dp0.venv\Scripts\python.exe" tools\make_cert.py || exit /b 1
"%~dp0.venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8443 --ws-per-message-deflate false --ssl-certfile data\certs\cert.pem --ssl-keyfile data\certs\key.pem
