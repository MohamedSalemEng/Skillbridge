# Starts the backend (port 8000) and frontend (port 5173) in two windows and opens the app.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; .\.venv\Scripts\uvicorn.exe app.main:app --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm run dev"
Start-Sleep -Seconds 6
Start-Process "http://localhost:5173"
Write-Host "Students and employers: http://localhost:5173 (student1@skillbridge-demo.com / Demo12345!)  Administrator: http://admin.localhost:5173 (admin@skillbridge-demo.com / Demo12345!)  API docs: http://localhost:8000/docs"
