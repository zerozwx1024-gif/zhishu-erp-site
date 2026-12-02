$ErrorActionPreference = 'Stop'

$root = $PSScriptRoot
$backendDir = Join-Path $root 'backend'
$frontendDir = Join-Path $root 'frontend'
$python = if ($env:ERP_PYTHON) {
  $env:ERP_PYTHON
} elseif (Test-Path (Join-Path $backendDir '.venv\Scripts\python.exe')) {
  (Resolve-Path (Join-Path $backendDir '.venv\Scripts\python.exe')).Path
} else {
  'python'
}

function Test-PortListening([int]$Port) {
  return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

function Test-HttpReady([string]$Url) {
  try {
    $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 8
    return $response.StatusCode -ge 200 -and $response.StatusCode -lt 400
  } catch {
    return $false
  }
}

function Wait-HttpReady([string]$Url, [int]$TimeoutSeconds = 30) {
  $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
  while ((Get-Date) -lt $deadline) {
    if (Test-HttpReady $Url) {
      return $true
    }
    Start-Sleep -Milliseconds 500
  }
  return $false
}

function Stop-ProcessOnPort(
  [int]$Port,
  [string]$CommandLinePattern,
  [string]$Label
) {
  $connection = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
    Select-Object -First 1
  if (-not $connection) {
    return
  }
  $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($connection.OwningProcess)" -ErrorAction SilentlyContinue
  if (-not $process -or $process.CommandLine -notlike $CommandLinePattern) {
    throw "Port $Port is occupied by an unexpected process; cannot restart $Label."
  }
  Write-Host "Restarting unhealthy $Label on port $Port..."
  Stop-Process -Id $connection.OwningProcess -Force
  Start-Sleep -Milliseconds 700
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

$backendEnv = Read-KeyValueFile (Join-Path $backendDir ".env")
$dbHost = if ($backendEnv["DB_HOST"]) { $backendEnv["DB_HOST"] } else { "127.0.0.1" }
$dbPort = if ($backendEnv["DB_PORT"]) { [int]$backendEnv["DB_PORT"] } else { 3306 }
$onlinePort = if ($backendEnv["ERP_IMPORT_PORT"]) { [int]$backendEnv["ERP_IMPORT_PORT"] } else { 8003 }
$dbIsLocal = $dbHost -in @("127.0.0.1", "localhost", "::1")
if ($dbIsLocal -and $dbPort -ne 3306 -and -not (Test-PortListening $dbPort)) {
  Write-Host "Database tunnel is required on 127.0.0.1:$dbPort."
  Write-Host "Opening the SSH tunnel before starting the application..."
  & (Join-Path $root "start-dev.ps1")
  exit $LASTEXITCODE
}

Push-Location $backendDir
try {
  & $python manage.py migrate --noinput
} finally {
  Pop-Location
}

if (
  (Test-PortListening 8000) -and
  -not (Test-HttpReady "http://127.0.0.1:8000/api/health/")
) {
  Stop-ProcessOnPort 8000 "*manage.py*runserver*" "Django backend"
}

if (-not (Test-PortListening 8000)) {
  Start-Process `
    -FilePath $python `
    -ArgumentList @('manage.py', 'runserver', '127.0.0.1:8000') `
    -WorkingDirectory $backendDir `
    -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $root '.backend.log') `
    -RedirectStandardError (Join-Path $root '.backend.err.log')
}

if (
  (Test-PortListening 5173) -and
  -not (Test-HttpReady "http://127.0.0.1:5173")
) {
  Stop-ProcessOnPort 5173 "*vite*" "frontend"
}

if (-not (Test-PortListening 5173)) {
  Start-Process `
    -FilePath 'npm.cmd' `
    -ArgumentList @('run', 'dev') `
    -WorkingDirectory $frontendDir `
    -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $root '.frontend.log') `
    -RedirectStandardError (Join-Path $root '.frontend.err.log')
}

$env:SKIP_ONLINE_MIGRATE = '1'
if (
  (Test-PortListening $onlinePort) -and
  -not (Test-HttpReady "http://127.0.0.1:$onlinePort/api/health/")
) {
  Stop-ProcessOnPort $onlinePort "*amazon_import_service.py*" "online service"
}
& (Join-Path $backendDir 'services\amazon\start_amazon_import_service.ps1')
Remove-Item Env:SKIP_ONLINE_MIGRATE -ErrorAction SilentlyContinue

$services = @(
  [PSCustomObject]@{ Name = 'Backend'; Port = 8000; Url = 'http://127.0.0.1:8000/api/health/' },
  [PSCustomObject]@{ Name = 'Frontend'; Port = 5173; Url = 'http://127.0.0.1:5173' },
  [PSCustomObject]@{ Name = 'Online service'; Port = $onlinePort; Url = "http://127.0.0.1:$onlinePort/api/health/" }
)
foreach ($service in $services) {
  $state = if (Wait-HttpReady $service.Url) { 'healthy' } else { 'failed' }
  Write-Output ("{0} {1}: {2}" -f $service.Name, $service.Url, $state)
}
