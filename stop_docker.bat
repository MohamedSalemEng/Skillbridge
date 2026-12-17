@echo off
cd /d "%~dp0"
rem Stops the containers. The database is kept; use "docker compose down -v" to wipe it.
docker compose down
pause
