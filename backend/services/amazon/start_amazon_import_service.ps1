$ErrorActionPreference = 'Stop'

$python = if ($env:ERP_PYTHON) {
  $env:ERP_PYTHON
} elseif (Test-Path (Join-Path $PSScriptRoot '..\..\.venv\Scripts\python.exe')) {
  (Resolve-Path (Join-Path $PSScriptRoot '..\..\.venv\Scripts\python.exe')).Path
} else {
  'python'
}
$service = Join-Path $PSScriptRoot 'amazon_import_service.py'
$worker = Join-Path $PSScriptRoot 'amazon_listing_worker.py'
$aiWorker = Join-Path $PSScriptRoot 'amazon_ai_worker.py'
$serviceLog = Join-Path $PSScriptRoot '.amazon_import_service.log'
$serviceErr = Join-Path $PSScriptRoot '.amazon_import_service.err.log'
$workerLog = Join-Path $PSScriptRoot '.amazon_listing_worker.log'
$workerErr = Join-Path $PSScriptRoot '.amazon_listing_worker.err.log'
$aiWorkerLog = Join-Path $PSScriptRoot '.amazon_ai_worker.log'
$aiWorkerErr = Join-Path $PSScriptRoot '.amazon_ai_worker.err.log'
$auditRelayLog = Join-Path $PSScriptRoot '.audit_relay.log'
$auditRelayErr = Join-Path $PSScriptRoot '.audit_relay.err.log'
$backendDir = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path

$backendEnvPath = Join-Path $backendDir '.env'
$envImportPort = if (Test-Path -LiteralPath $backendEnvPath) {
  $portLine = Get-Content -LiteralPath $backendEnvPath |
    Where-Object { $_ -match '^\s*ERP_IMPORT_PORT\s*=' } |
    Select-Object -First 1
  if ($portLine) {
    ($portLine -split '=', 2)[1].Trim()
  }
}
$importPort = if ($env:ERP_IMPORT_PORT) {
  $env:ERP_IMPORT_PORT
} elseif ($envImportPort) {
  $envImportPort
} else {
  '8003'
}
$env:ERP_IMPORT_PORT = $importPort
$env:AI_LISTING_WORKERS_ENABLED = 'false'
$env:PYTHONIOENCODING = 'utf-8'

function Get-PythonWorkerProcesses([string]$ScriptName) {
  return @(
    Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
      Where-Object {
        $_.Name -match '^python' -and
        $_.CommandLine -like "*$ScriptName*" -and
        $_.CommandLine -like "*$backendDir*"
      }
  )
}

function Stop-WorkerProcesses($Processes) {
  $processIds = @($Processes | ForEach-Object { [int]$_.ProcessId } | Select-Object -Unique)
  foreach ($processId in $processIds) {
    Stop-Process -Id $processId -Force -ErrorAction SilentlyContinue
  }
  Start-Sleep -Milliseconds 500
}

function Restart-WorkerIfStale(
  [string]$ScriptName,
  [string[]]$DependencyPaths
) {
  $processes = Get-PythonWorkerProcesses $ScriptName
  if (-not $processes.Count) {
    return
  }
  $latestSourceTime = (
    $DependencyPaths |
      ForEach-Object { (Get-Item -LiteralPath $_).LastWriteTimeUtc } |
      Sort-Object -Descending |
      Select-Object -First 1
  )
  $oldestProcessTime = (
    $processes |
      ForEach-Object { $_.CreationDate.ToUniversalTime() } |
      Sort-Object |
      Select-Object -First 1
  )
  if ($oldestProcessTime -lt $latestSourceTime) {
    Write-Output "Restarting stale worker: $ScriptName"
    Stop-WorkerProcesses $processes
  }
}

if ($env:SKIP_ONLINE_MIGRATE -ne '1') {
  Push-Location (Join-Path $PSScriptRoot '..\..')
  try {
    & $python manage.py migrate --noinput
  } finally {
    Pop-Location
  }
}

$listener = Get-NetTCPConnection -LocalPort ([int]$importPort) -State Listen -ErrorAction SilentlyContinue
if ($listener) {
  $listenerProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
  $serviceSource = Get-Item -LiteralPath $service
  if (
    $listenerProcess.CommandLine -like '*amazon_import_service.py*' -and
    $listenerProcess.CreationDate.ToUniversalTime() -lt $serviceSource.LastWriteTimeUtc
  ) {
    Write-Output 'Restarting stale online service'
    Stop-Process -Id $listener.OwningProcess -Force
    Start-Sleep -Milliseconds 500
    $listener = $null
  }
}
if (-not $listener) {
  Start-Process -FilePath $python -ArgumentList @($service) -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -RedirectStandardOutput $serviceLog -RedirectStandardError $serviceErr
}

$auditRelay = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
  Where-Object {
    $_.Name -match '^python' -and
    $_.CommandLine -match 'manage\.py\s+run_audit_relay' -and
    $_.CommandLine -like "*$backendDir*"
  }
if (-not $auditRelay) {
  Start-Process -FilePath $python -ArgumentList @('manage.py', 'run_audit_relay') -WorkingDirectory $backendDir -WindowStyle Hidden -RedirectStandardOutput $auditRelayLog -RedirectStandardError $auditRelayErr
}

Restart-WorkerIfStale 'amazon_listing_worker.py' @(
  $worker,
  $service,
  (Join-Path $PSScriptRoot 'amazon_listing_scraper.py')
)
Restart-WorkerIfStale 'amazon_ai_worker.py' @(
  $aiWorker,
  $service,
  (Join-Path $PSScriptRoot 'ai_provider.py')
)

if (-not (Get-PythonWorkerProcesses 'amazon_listing_worker.py').Count) {
  Start-Process -FilePath $python -ArgumentList @($worker) -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -RedirectStandardOutput $workerLog -RedirectStandardError $workerErr
}
if (-not (Get-PythonWorkerProcesses 'amazon_ai_worker.py').Count) {
  Start-Process -FilePath $python -ArgumentList @($aiWorker) -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -RedirectStandardOutput $aiWorkerLog -RedirectStandardError $aiWorkerErr
}
