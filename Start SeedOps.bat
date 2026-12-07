@echo off
setlocal
cd /d "%~dp0"
set PY=
where py >nul 2>nul && set PY=py
if "%PY%"=="" where python >nul 2>nul && set PY=python
if "%PY%"=="" (
  echo Python 3.10+ was not found. Install Python, then run this file again.
  pause & exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo First start: preparing SeedOps, this happens once...
  %PY% -m venv .venv || (echo Could not create the environment. & pause & exit /b 1)
  ".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt --quiet || (echo Install failed. & pause & exit /b 1)
)
".venv\Scripts\python.exe" run.py
