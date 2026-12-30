@echo off
cd /d "%~dp0"
if not exist "frontend\dist\index.html" (
  pushd frontend
  call npm ci
  if errorlevel 1 goto fail
  call npm run build
  if errorlevel 1 goto fail
  popd
)
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo SpendLens: open http://127.0.0.1:8000
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 goto fail
goto end
:fail
echo Setup failed. Check Python installation and see README.md.
pause
:end
