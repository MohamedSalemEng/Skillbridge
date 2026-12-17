# Starts the backend (port 8000) and frontend (port 5173) in two windows and opens the app.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
# Local email inbox (Mailpit): receives SkillBridge's emails on port 1025, shows them on http://localhost:8025.
$mailpit = Join-Path $root "tools\mailpit\mailpit.exe"
if ((Test-Path $mailpit) -and -not (Get-Process mailpit -ErrorAction SilentlyContinue)) {
  Start-Process $mailpit -ArgumentList "--listen", "127.0.0.1:8025", "--smtp", "127.0.0.1:1025" -WindowStyle Minimized
}
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; .\.venv\Scripts\uvicorn.exe app.main:app --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm run dev"
Start-Sleep -Seconds 6
Start-Process "http://localhost:5173"
Write-Host "Students and employers: http://localhost:5173 (student1@skillbridge-demo.com / Demo12345!)  Administrator: http://admin.localhost:5173 (admin@skillbridge-demo.com / Demo12345!)  API docs: http://localhost:8000/docs"
if (Test-Path $mailpit) { Write-Host "Emails (verification, password reset): http://localhost:8025" }
