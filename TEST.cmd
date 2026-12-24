@echo off
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -m unittest discover -s tests -v
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo Python 3.10+ not found. Run SETUP.cmd first.
    pause
    exit /b 1
  )
  python -m unittest discover -s tests -v
)
echo.
pause
