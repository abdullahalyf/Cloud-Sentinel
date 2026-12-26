@echo off
cd /d "%~dp0"
title CloudSentinel live demo
".venv\Scripts\python.exe" live_demo\run.py %*
echo.
echo The demo has stopped.
pause
