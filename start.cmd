@echo off
cd /d "%~dp0"
set "SHOP_PY=python"
if exist ".venv\Scripts\python.exe" set "SHOP_PY=.venv\Scripts\python.exe"
"%SHOP_PY%" main.py
if not errorlevel 1 exit /b 0
pause
exit /b 1
