# Installs Mailpit, a local email inbox, and points SkillBridge at it. Safe to run more than once.
#   powershell -ExecutionPolicy Bypass -File .\install_mailpit.ps1
# SkillBridge's emails (verification, password reset) then appear at http://localhost:8025.
# Nothing leaves this computer: Mailpit only catches the emails, it never sends them on.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$dir = Join-Path $root "tools\mailpit"
$exe = Join-Path $dir "mailpit.exe"

if (-not (Test-Path $exe)) {
  Write-Host "Downloading Mailpit from GitHub (about 11 MB)..."
  New-Item -ItemType Directory -Force $dir | Out-Null
  $arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "arm64" } else { "amd64" }
  $zip = Join-Path $dir "mailpit.zip"
  try {
    Invoke-WebRequest -UseBasicParsing "https://github.com/axllent/mailpit/releases/latest/download/mailpit-windows-$arch.zip" -OutFile $zip
    Expand-Archive -Force $zip $dir
    Remove-Item $zip
  } catch {
    Write-Host "Could not download Mailpit: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Emails keep going to the built-in page http://localhost:5173/dev/mailbox." -ForegroundColor Yellow
    exit 1
  }
}
Write-Host "Mailpit is in $dir"

# Set the Gmail account aside, or the next start would switch back to it. Rename the file to email.env to use it again.
$account = Join-Path $root "email.env"
if (Test-Path $account) {
  Move-Item -Force $account "$account.off"
  Write-Host "Real email is switched off (account kept in email.env.off)." -ForegroundColor Yellow
}
$dockerEnv = Join-Path $root ".env"
if (Test-Path $dockerEnv) {
  $rest = @(Get-Content $dockerEnv | Where-Object { $_ -notmatch '^(SMTP_[A-Z]+|DEV_MAILBOX|MAIL_VIEWER_URL)=' })
  if ($rest.Count) { $rest | Set-Content -Encoding ascii $dockerEnv } else { Remove-Item -Force $dockerEnv }
}

# Point the backend at Mailpit: replace any earlier email lines in backend\.env.
$envFile = Join-Path $root "backend\.env"
if (Test-Path $envFile) {
  $keep = Get-Content $envFile | Where-Object { $_ -notmatch '^(SMTP_HOST|SMTP_PORT|SMTP_STARTTLS|SMTP_USER|SMTP_PASSWORD|DEV_MAILBOX|MAIL_VIEWER_URL)=' }
  $keep + @(
    "SMTP_HOST=localhost",
    "SMTP_PORT=1025",
    "SMTP_STARTTLS=false",
    "DEV_MAILBOX=false",
    "MAIL_VIEWER_URL=http://localhost:8025"
  ) | Set-Content -Encoding ascii $envFile
  Write-Host "backend\.env now sends emails to Mailpit." -ForegroundColor Green
} else {
  Write-Host "backend\.env not found: run setup_windows first, then this script again." -ForegroundColor Yellow
}
Write-Host "Restart the app with run_windows.bat. Emails: http://localhost:8025" -ForegroundColor Green
