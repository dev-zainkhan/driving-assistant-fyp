@echo off
REM Builds the release APK: build\app\outputs\flutter-apk\app-release.apk
cd /d "%~dp0"
where flutter >nul 2>nul || set "PATH=D:\flutter\bin;%PATH%"
if exist "D:\Android\Sdk" set "ANDROID_HOME=D:\Android\Sdk"
call flutter pub get || exit /b 1
call flutter build apk --release
