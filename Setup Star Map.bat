@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo Python 3.12 or newer was not found.
    echo Install Python from https://www.python.org/downloads/ and run Setup again.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating the local environment...
    python -m venv .venv
    if errorlevel 1 (
        echo Could not create .venv.
        pause
        exit /b 1
    )
)

echo Installing GUI dependencies...
".venv\Scripts\python.exe" -m pip install -r requirements-gui.txt
if errorlevel 1 (
    echo Setup failed while installing dependencies.
    pause
    exit /b 1
)

echo.
echo Setup complete.
echo Next time, double-click Start Star Map.bat.
pause

