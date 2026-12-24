@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0PUBLISH_TO_GITHUB.ps1"
if errorlevel 1 echo.
if errorlevel 1 pause
