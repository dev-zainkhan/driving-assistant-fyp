@echo off
REM React Native app: double-click to build the APK and install it on a phone connected by USB.
REM Needs Node.js 20+, JDK 17 and the Android SDK (Android Studio). Without them, download the ready
REM APK from the GitHub Releases page instead (see README.md).
setlocal
cd /d "%~dp0"
title React Native app
where npm >nul 2>nul || (echo [ERROR] Install Node.js 20 LTS from https://nodejs.org. & pause & exit /b 1)
if not exist node_modules\react-native (
  echo Installing the packages ^(once^)
  call npm install --no-audit --no-fund || (pause & exit /b 1)
)
echo Building the APK ^(a few minutes the first time^)
pushd android
call gradlew.bat assembleRelease || (popd & pause & exit /b 1)
popd
set "APK=%~dp0android\app\build\outputs\apk\release\app-release.apk"
echo APK: %APK%
where adb >nul 2>nul || set "PATH=%LOCALAPPDATA%\Android\Sdk\platform-tools;%PATH%"
adb get-state >nul 2>nul && (adb install -r "%APK%" && echo Installed on the phone.) || echo No phone found by USB: copy the APK to the phone and open it to install.
pause
endlocal
