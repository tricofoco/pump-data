@echo off
REM Run the app from source (development). Sets up .venv on first use.
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo First run: creating .venv and installing dependencies ...
    py -3 -m venv .venv 2>nul || python -m venv .venv || exit /b 1
    ".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
    ".venv\Scripts\python.exe" -m pip install --quiet -e ".[dev]" || exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m pump_curves
