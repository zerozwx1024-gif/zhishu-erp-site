param(
  [string]$ServerHost = '101.200.165.68',
  [string]$ServerUser = 'root',
  [string]$SshKey = 'C:\Users\Administrator\.ssh\zhishu-erp-deploy',
  [switch]$SkipFrontend,
  [switch]$SkipTests,
  [switch]$FreshFrontendInstall
)

$ErrorActionPreference = 'Stop'

function Invoke-Checked {
  param(
    [Parameter(Mandatory = $true)][string]$FilePath,
    [string[]]$ArgumentList = @(),
    [Parameter(Mandatory = $true)][string]$Description
  )

  & $FilePath @ArgumentList
  if ($LASTEXITCODE -ne 0) {
    throw "$Description failed with exit code $LASTEXITCODE."
  }
}

$repoRoot = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
$frontendRoot = Join-Path $repoRoot 'frontend'
$distRoot = Join-Path $frontendRoot 'dist'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$commit = (git -C $repoRoot rev-parse --short HEAD).Trim()
if ($LASTEXITCODE -ne 0) {
  throw 'Failed to resolve the current Git commit.'
}

$dirty = git -C $repoRoot status --porcelain
if ($dirty) {
  throw 'Working tree is not clean. Commit the source before deploying.'
}

$tempRoot = Join-Path ([IO.Path]::GetTempPath()) "zhishu-deploy-$stamp"
$backendArchive = Join-Path $tempRoot 'backend.tar'
$frontendArchive = Join-Path $tempRoot 'frontend-dist.tar.gz'
$remoteBackend = "/tmp/zhishu-backend-$stamp.tar"
$remoteFrontend = "/tmp/zhishu-frontend-$stamp.tar.gz"
$remoteScript = "/tmp/zhishu-remote-deploy-$stamp.sh"
$sshOptions = @('-i', $SshKey, '-o', 'StrictHostKeyChecking=no')

New-Item -ItemType Directory -Path $tempRoot -Force | Out-Null

try {
  Invoke-Checked -FilePath 'git' `
    -ArgumentList @(
      '-C', $repoRoot,
      'archive',
      '--format=tar',
      "--output=$backendArchive",
      'HEAD',
      'backend',
      'deploy'
    ) `
    -Description 'Create backend source archive'

  if (-not $SkipFrontend) {
    Push-Location $frontendRoot
    try {
      $requiredTools = @(
        (Join-Path $frontendRoot 'node_modules\.bin\vite.cmd'),
        (Join-Path $frontendRoot 'node_modules\.bin\vitest.cmd'),
        (Join-Path $frontendRoot 'node_modules\.bin\eslint.cmd')
      )
      $needsInstall = $FreshFrontendInstall -or
        -not (Test-Path 'node_modules') -or
        ($requiredTools | Where-Object { -not (Test-Path -LiteralPath $_) })
      if ($needsInstall) {
        Invoke-Checked -FilePath 'npm' -ArgumentList @('ci') `
          -Description 'Install frontend dependencies'
      }
      if (-not $SkipTests) {
        Invoke-Checked -FilePath 'npm' -ArgumentList @('run', 'lint') `
          -Description 'Run frontend lint'
        Invoke-Checked -FilePath 'npm' -ArgumentList @('run', 'test') `
          -Description 'Run frontend tests'
      }
      Invoke-Checked -FilePath 'npm' -ArgumentList @('run', 'build') `
        -Description 'Build frontend'
    } finally {
      Pop-Location
    }
    Invoke-Checked -FilePath 'tar' `
      -ArgumentList @('-C', $distRoot, '-czf', $frontendArchive, '.') `
      -Description 'Create frontend artifact archive'
  }

  Invoke-Checked -FilePath 'scp' `
    -ArgumentList (@($sshOptions) + @(
      $backendArchive,
      "${ServerUser}@${ServerHost}:$remoteBackend"
    )) `
    -Description 'Upload backend archive'
  Invoke-Checked -FilePath 'scp' `
    -ArgumentList (@($sshOptions) + @(
      (Join-Path $PSScriptRoot 'remote-deploy.sh'),
      "${ServerUser}@${ServerHost}:$remoteScript"
    )) `
    -Description 'Upload remote deployment script'
  if (-not $SkipFrontend) {
    Invoke-Checked -FilePath 'scp' `
      -ArgumentList (@($sshOptions) + @(
        $frontendArchive,
        "${ServerUser}@${ServerHost}:$remoteFrontend"
      )) `
      -Description 'Upload frontend archive'
  }

  $remoteFrontendArg = if ($SkipFrontend) { '-' } else { $remoteFrontend }
  Invoke-Checked -FilePath 'ssh' `
    -ArgumentList (@($sshOptions) + @(
      "${ServerUser}@${ServerHost}",
      "bash '$remoteScript' '$remoteBackend' '$remoteFrontendArg' '$stamp' '$commit'"
    )) `
    -Description 'Remote deployment'
} finally {
  if (Test-Path -LiteralPath $tempRoot) {
    Remove-Item -LiteralPath $tempRoot -Recurse -Force
  }
}
