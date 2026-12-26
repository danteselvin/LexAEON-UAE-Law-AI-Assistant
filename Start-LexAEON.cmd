@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if exist "tmp\compact-env\Scripts\python.exe" set "PY=tmp\compact-env\Scripts\python.exe"
if not exist "%PY%" (
    echo Follow the compact installation steps in README.md first.
    pause
    exit /b 1
)
set "LEX_RETRIEVAL=compact"
set "LEX_OLLAMA=false"
set "LEX_UPLOADS=true"
set "OMP_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
"%PY%" -m backend.download_models
if errorlevel 1 (
    echo Model verification failed. Check the connection and try again.
    pause
    exit /b 1
)
echo Open http://127.0.0.1:8000/app when startup completes. Press Ctrl+C to stop.
"%PY%" -m uvicorn backend.app:app --host 127.0.0.1 --port 8000 --workers 1 --limit-concurrency 12
if errorlevel 1 pause
