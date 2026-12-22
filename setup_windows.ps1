# SkillBridge one-time setup for Windows (PowerShell). Run from the project root:
#   powershell -ExecutionPolicy Bypass -File .\setup_windows.ps1
# Needs: Python 3.11+, Node 20+, PostgreSQL 16 (with psql on PATH). Then use run_windows.ps1 to start.
$ErrorActionPreference = "Stop"
function Need($cmd, $hint) { if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { Write-Host "Missing: $cmd. $hint" -ForegroundColor Red; exit 1 } }
Need python "Install Python 3.11+ from python.org and tick 'Add to PATH'."
Need node   "Install Node 20+ from nodejs.org."
Need psql   "Install PostgreSQL 16 and add its bin folder to PATH."

$pgPass = Read-Host "PostgreSQL password for user 'postgres'"
$env:PGPASSWORD = $pgPass
foreach ($db in @("skillbridge", "skillbridge_test")) {
  $exists = psql -h localhost -U postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$db'"
  if (-not $exists) { psql -h localhost -U postgres -c "CREATE DATABASE $db" }
}

Set-Location backend
if (-not (Test-Path .\.venv\Scripts\python.exe)) { python -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install -q -r requirements.txt
$secret = -join ((48..57) + (97..122) | Get-Random -Count 40 | ForEach-Object { [char]$_ })
$pw = [uri]::EscapeDataString($pgPass)
@"
DATABASE_URL=postgresql+psycopg://postgres:$pw@localhost:5432/skillbridge
JWT_SECRET=$secret
JWT_EXPIRE_MINUTES=60
CORS_ORIGINS=http://localhost:5173
SEED_PASSWORD=Demo12345!
ADMIN_HOST=admin.localhost
"@ | Set-Content -Encoding ascii .env
& .\.venv\Scripts\alembic.exe upgrade head
& .\.venv\Scripts\python.exe -m app.seed
Set-Location ..\frontend
npm install
Set-Location ..
# Real email through Gmail: uses email.env when it is there, else asks for the account. Mailpit only when skipped.
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
& powershell -ExecutionPolicy Bypass -File (Join-Path $here "email_setup.ps1") -IfNeeded
if ($LASTEXITCODE -ne 0) { & powershell -ExecutionPolicy Bypass -File (Join-Path $here "install_mailpit.ps1") }
Write-Host "Setup done. Start the app with: powershell -ExecutionPolicy Bypass -File .\run_windows.ps1" -ForegroundColor Green
