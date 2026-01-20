\
        # Run this PowerShell script from the folder where you extracted the ZIP.
        # It creates and activates a venv, installs requirements, and (optionally) attempts to create the DB using psql if available.
        param(
            [string]$ProjectRoot = (Get-Location).Path
        )

        Write-Host "Project root: $ProjectRoot"

        # 1) Create & activate venv
        if (-not (Test-Path "$ProjectRoot\venv")) {
            python -m venv "$ProjectRoot\venv"
        }

        Write-Host "Activating venv..."
        & "$ProjectRoot\venv\Scripts\Activate.ps1"

        # 2) Install requirements
        Write-Host "Installing Python packages..."
        pip install -r "$ProjectRoot\backend\requirements.txt"

        # 3) Try to create DB (only if psql is on PATH)
        $psql = "psql"
        try {
            $ver = & $psql --version 2>$null
            if ($LASTEXITCODE -eq 0) {
                Write-Host "psql found. Attempting to create 'resume_db' using user postgres (password 'postgres')..."
                $env:PGPASSWORD = "postgres"
                & $psql -U postgres -h localhost -p 5432 -c "CREATE DATABASE resume_db;" || Write-Host "DB create command returned non-zero (it may already exist)."
            } else {
                Write-Host "psql not found in PATH. Please create the DB manually (pgAdmin or installer)."
            }
        } catch {
            Write-Host "psql not available. Create the DB manually using pgAdmin or the SQL Shell (psql)."
        }

        Write-Host "Setup finished. Start server with: uvicorn backend.app:app --reload --port 8000"
