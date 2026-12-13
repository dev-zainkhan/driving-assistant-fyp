@echo off
REM Flutter app: double-click to build the APK and install it on a phone connected by USB.
REM Needs the Flutter SDK (flutter.dev) and the Android SDK. Without them, download the ready APK
REM from the GitHub Releases page instead (see README.md).
setlocal
cd /d "%~dp0"
title Flutter app
where flutter >nul 2>nul || set "PATH=D:\flutter\bin;C:\flutter\bin;C:\src\flutter\bin;%PATH%"
where flutter >nul 2>nul || (echo [ERROR] Flutter not found. Install it from https://flutter.dev and add flutter\bin to PATH. & pause & exit /b 1)
call flutter pub get || (pause & exit /b 1)
echo Building the APK ^(a few minutes the first time^)
call flutter build apk --release || (pause & exit /b 1)
set "APK=%~dp0build\app\outputs\flutter-apk\app-release.apk"
echo APK: %APK%
where adb >nul 2>nul || set "PATH=%LOCALAPPDATA%\Android\Sdk\platform-tools;%PATH%"
adb get-state >nul 2>nul && (adb install -r "%APK%" && echo Installed on the phone.) || echo No phone found by USB: copy the APK to the phone and open it to install.
pause
endlocal
