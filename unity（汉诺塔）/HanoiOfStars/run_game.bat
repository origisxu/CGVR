@echo off
setlocal
cd /d "%~dp0"
if not exist "Build\StarHanoi.exe" (
    echo [ERROR] Build\StarHanoi.exe not found. Build it in Unity first.
    pause
    exit /b 1
)
start "" "Build\StarHanoi.exe" -screen-width 1600 -screen-height 900 -screen-fullscreen 0