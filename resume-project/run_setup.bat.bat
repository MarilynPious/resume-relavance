@echo off
REM --- run_setup.bat: create venv and install requirements (one time) ---
SET PROJECT_ROOT=%~dp0
echo Project root: %PROJECT_ROOT%

REM 1) create venv if not exists
if not exist "%PROJECT_ROOT%venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv "%PROJECT_ROOT%venv"
) else (
    echo Virtual environment already exists.
)

REM 2) activate venv for this script (use path to venv python directly)
SET VENV_PY=%PROJECT_ROOT%venv\Scripts\python.exe

if not exist "%VENV_PY%" (
    echo ERROR: venv python not found. Ensure Python is installed and in PATH.
    pause
    exit /b 1
)

REM 3) upgrade pip & install requirements
echo Upgrading pip...
"%VENV_PY%" -m pip install --upgrade pip setuptools wheel
echo Installing backend requirements...
"%VENV_PY%" -m pip install -r "%PROJECT_ROOT%backend\requirements.txt"

echo Setup finished.
pause
