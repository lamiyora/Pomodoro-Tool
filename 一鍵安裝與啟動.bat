DOS
@echo off
cd /d "%~dp0"

echo [1/3] Checking Python virtual environment...
if not exist ".venv\Scripts\pythonw.exe" (
    echo Creating .venv ...
    py -m venv .venv 2>nul || python -m venv .venv
    if not exist ".venv\Scripts\pythonw.exe" (
        echo [ERROR] Python 3.12+ not found in PATH.
        pause
        exit /b 1
    )
)

echo [2/3] Installing required packages...
".venv\Scripts\python.exe" -m pip install -r requirements.txt

echo [3/3] Launching FocusFlow...
start "" ".venv\Scripts\pythonw.exe" "%~dp0main.py"
exit /b 0