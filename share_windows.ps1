# Starts SkillBridge with a free Cloudflare tunnel, so Google Calendar can reach the calendar feed link.
#   Double-click share_windows.bat (close the windows from run_windows.bat first).
# The tunnel gives the site a temporary https://<random-words>.trycloudflare.com address that forwards to this
# computer while the tunnel window is open. No Cloudflare account is needed. The address changes every time
# this script runs, so add the calendar to Google again after each run (Calendar > Add to Google Calendar).
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$dir = Join-Path $root "tools\cloudflared"
$exe = Join-Path $dir "cloudflared.exe"
$log = Join-Path $dir "tunnel.log"
$envFile = Join-Path $root "backend\.env"

if (-not (Test-Path $envFile)) {
  Write-Host "backend\.env not found: run setup_windows.bat first." -ForegroundColor Red; exit 1
}
# The API reads PUBLIC_URL when it starts, so an API that is already running would keep the old address.
if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) {
  Write-Host "SkillBridge is already running. Close its backend and frontend windows, then run this again." -ForegroundColor Red
  exit 1
}

# 1. Get cloudflared (once).
if (-not (Test-Path $exe)) {
  Write-Host "Downloading cloudflared from GitHub (about 60 MB, once)..."
  New-Item -ItemType Directory -Force $dir | Out-Null
  $arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "arm64" } elseif ([Environment]::Is64BitOperatingSystem) { "amd64" } else { "386" }
  try {
    Invoke-WebRequest -UseBasicParsing "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-$arch.exe" -OutFile $exe
  } catch {
    Write-Host "Could not download cloudflared: $($_.Exception.Message)" -ForegroundColor Red; exit 1
  }
}

# 2. Start the tunnel to the web client (port 5173) and wait for its address.
Get-Process cloudflared -ErrorAction SilentlyContinue | Stop-Process -Force
if (Test-Path $log) { Remove-Item $log -Force }
Start-Process $exe -ArgumentList "tunnel", "--no-autoupdate", "--url", "http://localhost:5173", "--logfile", "`"$log`"" -WindowStyle Minimized
Write-Host -NoNewline "Opening the tunnel"
$url = $null
for ($i = 0; $i -lt 45 -and -not $url; $i++) {
  Start-Sleep -Seconds 1; Write-Host -NoNewline "."
  if (Test-Path $log) {
    $m = Select-String -Path $log -Pattern "https://[a-z0-9-]+\.trycloudflare\.com" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($m) { $url = $m.Matches[0].Value }
  }
}
Write-Host ""
if (-not $url) {
  Write-Host "The tunnel did not start. Check your internet connection; details are in tools\cloudflared\tunnel.log." -ForegroundColor Red
  Get-Process cloudflared -ErrorAction SilentlyContinue | Stop-Process -Force
  exit 1
}

# 3. Tell the API its public address (used only for the calendar feed link).
$keep = Get-Content $envFile | Where-Object { $_ -notmatch '^PUBLIC_URL=' }
$keep + @("PUBLIC_URL=$url") | Set-Content -Encoding ascii $envFile

# 4. Start SkillBridge as usual.
& (Join-Path $root "run_windows.ps1")
Write-Host ""
Write-Host "Public address: $url" -ForegroundColor Green
Write-Host "Google Calendar: log in, open Calendar > Add to Google Calendar, and use the link it shows."
Write-Host "Keep this computer on and the minimized cloudflared window open while Google should reach it."
Write-Host "To stop the tunnel, close the cloudflared window (or run run_windows.bat next time)."
