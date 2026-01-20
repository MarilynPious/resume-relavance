@echo off
REM --- run_backend.bat: start the FastAPI backend (use from project root) ---
SET PROJECT_ROOT=%~dp0
SET VENV_PY=%PROJECT_ROOT%venv\Scripts\python.exe

if not exist "%VENV_PY%" (
    echo Virtualenv not found. Run run_setup.bat first.
    pause
    exit /b 1
)

REM Optional: set DATABASE_URL env var for this process only (edit if your DB creds differ)
SET DATABASE_URL=postgresql://postgres:postgres@localhost:5432/resume_db
echo Using DATABASE_URL=%DATABASE_URL%

REM Start the server (no PowerShell). Use module mode so uvicorn is invoked via the venv Python
"%VENV_PY%" -m uvicorn backend.app:app --reload --port 8000
