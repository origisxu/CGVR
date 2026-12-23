@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] .venv not found.
    pause
    exit /b 1
)
echo === generate OBJ meshes ===
".venv\Scripts\python.exe" gen_assets.py || goto :err
echo.
echo === generate textures ===
".venv\Scripts\python.exe" textures.py || goto :err
echo.
echo === generate audio ===
".venv\Scripts\python.exe" audio.py || goto :err
echo.
echo Done. Resources synced to Unity project.
pause
exit /b 0
:err
echo Failed.
pause
exit /b 1