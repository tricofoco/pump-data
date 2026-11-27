@echo off
REM ============================================================
REM  Build the portable PumpCurveDesigner.exe (Windows).
REM  Creates/updates the local .venv, installs the build tools
REM  into it (never into your global Python), runs the tests and
REM  produces a single self-contained dist\PumpCurveDesigner.exe.
REM  The result runs on any Windows PC: no Python, no installation.
REM ============================================================
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment in .venv ...
    py -3 -m venv .venv 2>nul || python -m venv .venv || goto :error
)
set "PY=.venv\Scripts\python.exe"

echo Installing dependencies into .venv ...
"%PY%" -m pip install --quiet --upgrade pip || goto :error
"%PY%" -m pip install --quiet -e ".[dev,build]" || goto :error

echo Running tests ...
"%PY%" -m pytest -q || goto :error

echo Building executable ...
"%PY%" -m PyInstaller --noconfirm --clean --distpath dist --workpath build ^
    packaging\PumpCurveDesigner.spec || goto :error

echo.
echo Done. Portable executable:
echo     %CD%\dist\PumpCurveDesigner.exe
goto :eof

:error
echo.
echo Build failed. See the error above.
exit /b 1
