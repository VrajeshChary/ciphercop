@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ============================================================
echo   GarudaSense - TGICCC Offline Command Console Launcher
echo   CipherCop 2026 Track 1 ^| Team Hacksmiths United
echo ============================================================

set "PY_CMD=python"
if exist ".venv\Scripts\python.exe" (
    echo [1/4] Activating local .venv...
    call ".venv\Scripts\activate.bat"
    set "PY_CMD=.venv\Scripts\python.exe"
) else (
    where python >nul 2>&1
    if errorlevel 1 (
        where py >nul 2>&1
        if errorlevel 1 (
            echo [ERROR] Python 3 not found in PATH. Install Python 3.11+ or create .venv.
            pause
            exit /b 1
        )
        set "PY_CMD=py -3"
    )
    echo [1/4] Using system Python...
)

if exist "scripts\preflight_tgiccc.py" (
    echo [2/4] Running TGICCC pre-flight verification...
    %PY_CMD% scripts\preflight_tgiccc.py --no-server
    if errorlevel 1 (
        echo [ERROR] Pre-flight check failed. Resolve errors above before launching.
        pause
        exit /b 1
    )
) else (
    echo [2/4] Skipping pre-flight script - not found.
)

%PY_CMD% scripts\preflight_tgiccc.py --running
if not errorlevel 1 goto ready
echo [3/4] Starting GarudaSense Command Gateway on http://127.0.0.1:8000 ...
start "GarudaSense Gateway" /min cmd /c "%PY_CMD% -m uvicorn backend.app:app --host 127.0.0.1 --port 8000"

echo [4/4] Waiting for /healthz HTTP 200...
powershell -NoProfile -Command "for ($i=0; $i -lt 40; $i++) { Start-Sleep -Milliseconds 500; try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/healthz' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch {} }; exit 1"
if errorlevel 1 (
    echo [ERROR] Server did not respond on http://127.0.0.1:8000/healthz
    pause
    exit /b 1
)

:ready
echo Launching http://127.0.0.1:8000 in default browser...
start "" "http://127.0.0.1:8000"
echo GarudaSense is LIVE at http://127.0.0.1:8000
endlocal
