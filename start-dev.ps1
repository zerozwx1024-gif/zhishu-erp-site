param(
  [string]$SshHost = "",
  [string]$SshUser = "",
  [int]$SshPort = 22,
  [int]$LocalDbPort = 3307,
  [string]$RemoteDbHost = "127.0.0.1",
  [int]$RemoteDbPort = 3306
)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$configPath = Join-Path $root ".tunnel.env"
$backendEnvPath = Join-Path $root "backend\.env"

function Test-PortListening([int]$Port) {
  return [bool](
    Get-NetTCPConnection `
      -LocalPort $Port `
      -State Listen `
      -ErrorAction SilentlyContinue
  )
}

function Read-KeyValueFile([string]$Path) {
  $values = @{}
  if (-not (Test-Path -LiteralPath $Path)) {
    return $values
  }
  foreach ($line in Get-Content -LiteralPath $Path) {
    $trimmed = $line.Trim()
    if (-not $trimmed -or $trimmed.StartsWith("#") -or $trimmed -notmatch "=") {
      continue
    }
    $key, $value = $trimmed -split "=", 2
    $values[$key.Trim()] = $value.Trim()
  }
  return $values
}

$config = Read-KeyValueFile $configPath
if (-not $SshHost) {
  $SshHost = $config["SSH_HOST"]
}
if (-not $SshUser) {
  $SshUser = $config["SSH_USER"]
}
if (-not $PSBoundParameters.ContainsKey("SshPort") -and $config["SSH_PORT"]) {
  $SshPort = [int]$config["SSH_PORT"]
}
if (
  -not $PSBoundParameters.ContainsKey("LocalDbPort") -and
  $config["LOCAL_DB_PORT"]
) {
  $LocalDbPort = [int]$config["LOCAL_DB_PORT"]
}
if (
  -not $PSBoundParameters.ContainsKey("RemoteDbHost") -and
  $config["REMOTE_DB_HOST"]
) {
  $RemoteDbHost = $config["REMOTE_DB_HOST"]
}
if (
  -not $PSBoundParameters.ContainsKey("RemoteDbPort") -and
  $config["REMOTE_DB_PORT"]
) {
  $RemoteDbPort = [int]$config["REMOTE_DB_PORT"]
}

$backendEnv = Read-KeyValueFile $backendEnvPath
$databaseHost = $backendEnv["DB_HOST"]
if ($backendEnv["DB_PORT"]) {
  $LocalDbPort = [int]$backendEnv["DB_PORT"]
}
if ($databaseHost -and $databaseHost -notin @("127.0.0.1", "localhost", "::1")) {
  Write-Host "Direct database host $databaseHost; SSH tunnel is not required." -ForegroundColor Cyan
  & (Join-Path $root "start-all.ps1")
  exit
}

if (-not $SshHost) {
  $SshHost = Read-Host "Cloud server public IP"
}
if (-not $SshUser) {
  $SshUser = Read-Host "SSH user (run whoami on the cloud server)"
}
if (
  $SshHost -notmatch "^[A-Za-z0-9.-]+$" -or
  $SshUser -notmatch "^[A-Za-z0-9._-]+$"
) {
  throw "Invalid SSH host or username format."
}

@(
  "SSH_HOST=$SshHost"
  "SSH_USER=$SshUser"
  "SSH_PORT=$SshPort"
  "LOCAL_DB_PORT=$LocalDbPort"
  "REMOTE_DB_HOST=$RemoteDbHost"
  "REMOTE_DB_PORT=$RemoteDbPort"
) | Set-Content -LiteralPath $configPath -Encoding utf8

if (-not (Get-Command ssh.exe -ErrorAction SilentlyContinue)) {
  throw "ssh.exe was not found. Install the Windows OpenSSH Client feature first."
}

if (-not (Test-PortListening $LocalDbPort)) {
  Write-Host "Opening the SSH database tunnel..." -ForegroundColor Cyan
  Write-Host "Enter the server password only in the new window; it is not saved."

  $forward = "$LocalDbPort`:$RemoteDbHost`:$RemoteDbPort"
  $destination = "$SshUser@$SshHost"
  $sshArguments = @(
    "-N"
    "-o", "ExitOnForwardFailure=yes"
    "-o", "ServerAliveInterval=30"
    "-o", "ServerAliveCountMax=3"
    "-p", "$SshPort"
    "-L", $forward
    $destination
  )
  $escapedArguments = $sshArguments | ForEach-Object {
    "'" + $_.Replace("'", "''") + "'"
  }
  $windowCommand = @"
Write-Host 'SSH database tunnel: $destination'
Write-Host 'Keep this window open; closing it disconnects the database.'
& ssh.exe $($escapedArguments -join " ")
Write-Host ''
Write-Host 'SSH tunnel stopped.' -ForegroundColor Yellow
Read-Host 'Press Enter to close this window'
"@
  $encodedCommand = [Convert]::ToBase64String(
    [Text.Encoding]::Unicode.GetBytes($windowCommand)
  )
  Start-Process `
    -FilePath "powershell.exe" `
    -ArgumentList @("-NoProfile", "-NoExit", "-EncodedCommand", $encodedCommand) `
    -WindowStyle Normal

  $connected = $false
  for ($attempt = 1; $attempt -le 180; $attempt++) {
    Start-Sleep -Milliseconds 500
    if (Test-PortListening $LocalDbPort) {
      $connected = $true
      break
    }
  }
  if (-not $connected) {
    throw "SSH tunnel was not established. Check the SSH window and the remote MySQL port mapping."
  }
}

Write-Host "Database tunnel is ready at 127.0.0.1:$LocalDbPort" -ForegroundColor Green
& (Join-Path $root "start-all.ps1")
