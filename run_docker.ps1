# Starts SkillBridge in Docker: PostgreSQL, the API, the web client and Mailpit.
# Needs Docker Desktop (https://www.docker.com/products/docker-desktop/) installed and running.
# Native commands (docker) write progress to stderr, so errors are checked with $LASTEXITCODE instead.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

# 1. Docker must be installed and running.
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  Write-Host "Docker is not installed. Install Docker Desktop, start it, then run this again." -ForegroundColor Red
  exit 1
}
docker info *> $null
if ($LASTEXITCODE -ne 0) {
  Write-Host "Docker Desktop is not running. Start it, wait until it says 'Engine running', then run this again." -ForegroundColor Red
  exit 1
}

# 2. The local (non-Docker) version uses the same ports, so it has to be stopped first.
$mp = Get-Process mailpit -ErrorAction SilentlyContinue
if ($mp) { Write-Host "Stopping the local Mailpit so Docker can use port 8025..."; $mp | Stop-Process -Force }
$busy = @()
foreach ($port in 8000, 8080, 8025) {
  $c = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
  if ($c) {
    $owner = (Get-Process -Id $c[0].OwningProcess -ErrorAction SilentlyContinue).ProcessName
    if ($owner -notmatch "docker|com.docker|wslrelay|vpnkit") { $busy += "$port ($owner)" }
  }
}
if ($busy.Count -gt 0) {
  Write-Host "These ports are in use: $($busy -join ', ')." -ForegroundColor Red
  Write-Host "Close the backend window from run_windows.bat (port 8000) and try again." -ForegroundColor Red
  exit 1
}

# 3. Real email through Gmail: uses email.env (or backend\.env) when it is there, else asks for the account.
& powershell -ExecutionPolicy Bypass -File (Join-Path $root "email_setup.ps1") -IfNeeded
$realEmail = ($LASTEXITCODE -eq 0)

# 4. Build and start everything in the background.
Write-Host "Building and starting the containers (the first time takes a few minutes)..."
docker compose up --build -d
if ($LASTEXITCODE -ne 0) { Write-Host "docker compose failed; see the messages above." -ForegroundColor Red; exit 1 }

# 5. Wait for the API (database migrations and demo data run first).
Write-Host -NoNewline "Waiting for the API"
$ok = $false
for ($i = 0; $i -lt 90; $i++) {
  try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop http://localhost:8080/api/health *> $null; $ok = $true; break }
  catch { Write-Host -NoNewline "."; Start-Sleep -Seconds 2 }
}
Write-Host ""
if (-not $ok) {
  Write-Host "The API did not start. Showing its log:" -ForegroundColor Red
  docker compose logs --tail 40 backend
  exit 1
}

Write-Host ""
Write-Host "SkillBridge is running in Docker:" -ForegroundColor Green
Write-Host "  Website:      http://localhost:8080"
Write-Host "  Admin site:   http://admin.localhost:8080"
Write-Host "  API docs:     http://localhost:8000/docs"
if ($realEmail) { Write-Host "  Emails:       sent to real inboxes" }
else { Write-Host "  Emails:       NOT delivered; read them at http://localhost:8025 (run email_setup.bat to send real email)" -ForegroundColor Yellow }
Write-Host ""
Write-Host "Logs: docker compose logs -f backend      Stop: stop_docker.bat"
Start-Process "http://localhost:8080"
