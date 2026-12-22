@echo off
cd /d "%~dp0"
powershell -ExecutionPolicy Bypass -File "%~dp0share_windows.ps1"
pause
