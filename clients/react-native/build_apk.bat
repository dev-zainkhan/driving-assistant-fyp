@echo off
REM Builds the React Native app as an APK you can copy to a phone and install.
REM The first build downloads about 1.5-2 GB (Gradle, Android libraries, NDK, CMake) and takes 15-30 minutes.
REM Output: android\app\build\outputs\apk\release\app-release.apk
REM Only phone processors (arm64-v8a, armeabi-v7a); add x86_64 for an emulator.
cd /d "%~dp0"
REM Gradle's download cache on D: (C: is nearly full on the MSI laptop)
if not defined GRADLE_USER_HOME if exist "D:\gradle-cache" set "GRADLE_USER_HOME=D:\gradle-cache"
if not exist node_modules call npm install || exit /b 1
cd /d "%~dp0android"
call "%~dp0android\gradlew.bat" assembleRelease -PreactNativeArchitectures=arm64-v8a,armeabi-v7a || exit /b 1
echo.
echo APK: %~dp0android\app\build\outputs\apk\release\app-release.apk
