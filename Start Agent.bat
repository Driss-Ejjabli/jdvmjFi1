@echo off
setlocal
cd /d "%~dp0"
set PY=
where py >nul 2>nul && set PY=py
if "%PY%"=="" where python >nul 2>nul && set PY=python
if "%PY%"=="" ( echo Python 3.10+ required. & pause & exit /b 1 )
if not exist ".venv\Scripts\python.exe" (
  %PY% -m venv .venv || (pause & exit /b 1)
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt --quiet
)
".venv\Scripts\python.exe" agent\seed_agent.py
