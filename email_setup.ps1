# Sets SkillBridge up to send real email through Gmail (address verification, password reset).
#   Double-click email_setup.bat. setup_windows, run_windows and run_docker also call this script.
# The Gmail address and app password are kept in email.env, next to this script. Git ignores that file, so the
# password never reaches GitHub. To let a teammate send email too, give them email.env privately: they put it
# in this folder and start the app as usual.
#   -IfNeeded   ask only when no email account is set up yet (used by the start scripts)
param([switch]$IfNeeded, [string]$SmtpHost = "smtp.gmail.com", [int]$SmtpPort = 587, [bool]$StartTls = $true)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$shared = Join-Path $root "email.env"
$backendEnv = Join-Path (Join-Path $root "backend") ".env"
$dockerEnv = Join-Path $root ".env"
$mailLine = '^(SMTP_HOST|SMTP_PORT|SMTP_STARTTLS|SMTP_USER|SMTP_PASSWORD|SMTP_FROM|DEV_MAILBOX|MAIL_VIEWER_URL)='

# The email settings in a file, or $null when it has none or only points at Mailpit.
function Read-Mail($path) {
  if (-not (Test-Path $path)) { return $null }
  $m = @{}
  foreach ($l in @(Get-Content $path)) { if ($l -match '^(SMTP_[A-Z]+)=(.*)$') { $m[$Matches[1]] = $Matches[2].Trim() } }
  if (-not $m["SMTP_HOST"] -or $m["SMTP_HOST"] -match '^(localhost|127\.0\.0\.1|mailpit)$') { return $null }
  if (-not $m["SMTP_USER"] -or -not $m["SMTP_PASSWORD"]) { return $null }
  if ("$($m['SMTP_USER']) $($m['SMTP_PASSWORD'])" -match 'your\.address@|your16letter') { return $null }  # .env.example values
  if (-not $m["SMTP_PORT"]) { $m["SMTP_PORT"] = "587" }
  if (-not $m["SMTP_STARTTLS"]) { $m["SMTP_STARTTLS"] = "true" }
  if (-not $m["SMTP_FROM"]) { $m["SMTP_FROM"] = "SkillBridge <$($m['SMTP_USER'])>" }
  return $m
}

function Mail-Lines($m) {
  foreach ($k in "SMTP_HOST", "SMTP_PORT", "SMTP_STARTTLS", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM") { "$k=$($m[$k])" }
}

# Replaces the email lines of a settings file and keeps every other line.
function Update-Env($path, $m) {
  $keep = @()
  if (Test-Path $path) { $keep = @(Get-Content $path | Where-Object { $_ -notmatch $mailLine }) }
  $new = @($keep) + @(Mail-Lines $m) + @("DEV_MAILBOX=false", "MAIL_VIEWER_URL=")
  $old = if (Test-Path $path) { @(Get-Content $path) } else { @() }
  if (($old -join "`n") -ne ($new -join "`n")) { $new | Set-Content -Encoding ascii $path }
}

function Save-Mail($m) {
  @("# SkillBridge email account. Private: share it only with the team, never on GitHub.") + @(Mail-Lines $m) | Set-Content -Encoding ascii $shared
}

function Use-Mail($m) {
  if (Test-Path $backendEnv) { Update-Env $backendEnv $m }
  Update-Env $dockerEnv $m
}

# Sends one email from the account to itself. Returns "" when it worked, else the reason.
function Test-Mail($m) {
  $client = $null
  try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $client = New-Object Net.Mail.SmtpClient($m["SMTP_HOST"], [int]$m["SMTP_PORT"])
    $client.EnableSsl = ($m["SMTP_STARTTLS"] -eq "true")
    $client.Timeout = 20000
    $client.UseDefaultCredentials = $false
    $client.Credentials = New-Object Net.NetworkCredential($m["SMTP_USER"], $m["SMTP_PASSWORD"])
    $client.Send($m["SMTP_USER"], $m["SMTP_USER"], "SkillBridge email is working", "SkillBridge on $([Environment]::MachineName) can now send email from this account.")
    return ""
  } catch {
    $e = $_.Exception
    while ($e.InnerException) { $e = $e.InnerException }
    return $e.Message
  } finally { if ($client) { $client.Dispose() } }
}

# 1. Already set up: by email.env (also one received from a teammate), or by backend\.env from before.
$mail = Read-Mail $shared
$fromFile = [bool]$mail
if (-not $mail) { $mail = Read-Mail $backendEnv }
if (-not $mail) { $mail = Read-Mail $dockerEnv }
if ($mail) {
  if (-not $fromFile) { Save-Mail $mail }
  Use-Mail $mail
  Write-Host "Email: SkillBridge sends real email from $($mail['SMTP_USER'])." -ForegroundColor Green
  if ($IfNeeded) { exit 0 }
  Write-Host "Sending a test email to $($mail['SMTP_USER'])..."
  $problem = Test-Mail $mail
  if (-not $problem) {
    Write-Host "It works. For a teammate: send them the file email.env privately (not through GitHub)." -ForegroundColor Green
    exit 0
  }
  Write-Host "The test email was not sent: $problem" -ForegroundColor Red
  Write-Host "Enter the account again below."
}

# 2. Ask for the account.
Write-Host ""
Write-Host "SkillBridge needs a Gmail account to send its emails." -ForegroundColor Cyan
Write-Host "  Got email.env from a teammate? Close this window, put the file in this folder and start again:"
Write-Host "    $root"
Write-Host "  Otherwise enter the Gmail address and its 16-letter app password (myaccount.google.com/apppasswords)."
Write-Host "  Without an account, press Enter: emails then stay on this computer and are NOT delivered."
while ($true) {
  Write-Host ""
  $user = (Read-Host "Gmail address (or Enter to skip)").Trim()
  if (-not $user) {
    Write-Host "Skipped: emails will NOT reach real inboxes. Run email_setup.bat to change this." -ForegroundColor Yellow
    exit 2
  }
  if ($user -notmatch '^[^@\s]+@[^@\s]+\.[^@\s]+$') { Write-Host "That is not an email address." -ForegroundColor Red; continue }
  $secure = Read-Host "App password (hidden while you type)" -AsSecureString
  $pass = (New-Object Net.NetworkCredential("", $secure)).Password -replace '\s', ''
  if (-not $pass) { Write-Host "The app password is empty." -ForegroundColor Red; continue }
  $mail = @{ SMTP_HOST = $SmtpHost; SMTP_PORT = "$SmtpPort"; SMTP_STARTTLS = "$StartTls".ToLower(); SMTP_USER = $user; SMTP_PASSWORD = $pass; SMTP_FROM = "SkillBridge <$user>" }
  Write-Host "Sending a test email to $user..."
  $problem = Test-Mail $mail
  if ($problem) {
    Write-Host "That did not work: $problem" -ForegroundColor Red
    Write-Host "Use an app password, not the normal Gmail password, and check the internet connection."
    continue
  }
  Save-Mail $mail
  Use-Mail $mail
  Write-Host "It works. SkillBridge now sends real email from $user." -ForegroundColor Green
  Write-Host "The account is saved in email.env, which is never pushed to GitHub."
  exit 0
}
