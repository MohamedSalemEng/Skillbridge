@echo off
cd /d "%~dp0"
powershell -ExecutionPolicy Bypass -File "%~dp0email_setup.ps1"
pause
