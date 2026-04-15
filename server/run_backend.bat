@echo off
setlocal

pushd %~dp0

where poetry >nul 2>nul
if errorlevel 1 (
  echo Poetry not found. Please install Poetry first.
  echo https://python-poetry.org/docs/
  pause
  exit /b 1
)

echo [1/3] Installing dependencies...
poetry install
if errorlevel 1 goto :error

echo [2/3] Installing Playwright Chromium (first run only)...
poetry run playwright install chromium
if errorlevel 1 goto :error

echo [3/3] Starting FastAPI backend...
poetry run uvicorn app.main:app --reload --port 8000

goto :eof

:error
echo Failed. Check the output above.
pause
exit /b 1
