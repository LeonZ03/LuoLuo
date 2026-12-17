@echo off
cd /d "%~dp0"
call npm run stop
if errorlevel 1 pause
