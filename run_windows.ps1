# Starts the backend (port 8000) and frontend (port 5173) in two windows and opens the app.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
# Real email through Gmail: uses email.env when it is there, else asks for the account.
& powershell -ExecutionPolicy Bypass -File (Join-Path $root "email_setup.ps1") -IfNeeded
$realEmail = ($LASTEXITCODE -eq 0)
# Only when that was skipped: the local inbox (Mailpit) catches the emails and shows them on http://localhost:8025.
$mailpit = Join-Path $root "tools\mailpit\mailpit.exe"
if (-not $realEmail -and (Test-Path $mailpit) -and -not (Get-Process mailpit -ErrorAction SilentlyContinue)) {
  Start-Process $mailpit -ArgumentList "--listen", "127.0.0.1:8025", "--smtp", "127.0.0.1:1025" -WindowStyle Minimized
}
# A tunnel address from share_windows.bat only works while its tunnel runs; without one, forget it again.
$envFile = Join-Path $root "backend\.env"
if ((Test-Path $envFile) -and -not (Get-Process cloudflared -ErrorAction SilentlyContinue)) {
  $lines = Get-Content $envFile
  if ($lines -match '^PUBLIC_URL=https://[a-z0-9-]+\.trycloudflare\.com') {
    $lines | Where-Object { $_ -notmatch '^PUBLIC_URL=' } | Set-Content -Encoding ascii $envFile
  }
}
# Bring the database up to date first (new tables after pulling a new version); does nothing when it already is.
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; .\.venv\Scripts\alembic.exe upgrade head; .\.venv\Scripts\uvicorn.exe app.main:app --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm run dev"
Start-Sleep -Seconds 6
Start-Process "http://localhost:5173"
Write-Host "Students and employers: http://localhost:5173 (student1@skillbridge-demo.com / Demo12345!)  Administrator: http://admin.localhost:5173 (admin@skillbridge-demo.com / Demo12345!)  API docs: http://localhost:8000/docs"
if ($realEmail) { Write-Host "Emails (verification, password reset) go to real inboxes." -ForegroundColor Green }
elseif (Test-Path $mailpit) { Write-Host "Emails are NOT delivered; read them at http://localhost:8025. Run email_setup.bat to send real email." -ForegroundColor Yellow }
else { Write-Host "Emails are NOT delivered; read them at http://localhost:5173/dev/mailbox. Run email_setup.bat to send real email." -ForegroundColor Yellow }
