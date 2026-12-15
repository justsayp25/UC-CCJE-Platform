@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py -3 run.py --network %*) || (python run.py --network %*)
echo.
pause
