@echo off
REM Runs the Flutter dashboard on the phone connected by USB.
REM The server (run_server.bat) must be running on this laptop.
cd /d "%~dp0"
REM Use Flutter / adb from PATH, or the folders used on the team laptop.
where flutter >nul 2>nul || set "PATH=D:\flutter\bin;%PATH%"
where adb >nul 2>nul || set "PATH=D:\Android\Sdk\platform-tools;%LOCALAPPDATA%\Android\Sdk\platform-tools;%PATH%"
where flutter >nul 2>nul || (echo [ERROR] Flutter not found. Install it and add flutter\bin to PATH. & pause & exit /b 1)
where adb >nul 2>nul || (echo [ERROR] adb not found. Add your Android SDK platform-tools folder to PATH. & pause & exit /b 1)
adb devices
REM The phone's localhost:8000 goes to this laptop's port 8000 over the USB cable (no Wi-Fi needed).
adb reverse tcp:8000 tcp:8000 || (echo [ERROR] No phone found. Turn on USB debugging and press Allow on the phone. & pause & exit /b 1)
call flutter pub get || (pause & exit /b 1)
call flutter run --release
