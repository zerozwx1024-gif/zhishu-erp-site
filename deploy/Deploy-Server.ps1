param(
  [string]$ServerHost = '101.200.165.68',
  [string]$ServerUser = 'root',
  [string]$SshKey = 'C:\Users\Administrator\.ssh\zhishu-erp-deploy',
  [switch]$SkipFrontend,
  [switch]$SkipTests,
  [switch]$FreshFrontendInstall
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
$frontendRoot = Join-Path $repoRoot 'frontend'
$distRoot = Join-Path $frontendRoot 'dist'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$commit = (git -C $repoRoot rev-parse --short HEAD).Trim()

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
  & git -C $repoRoot archive --format=tar --output=$backendArchive HEAD backend deploy
  if ($LASTEXITCODE -ne 0) {
    throw 'Failed to create backend source archive.'
  }

  if (-not $SkipFrontend) {
    Push-Location $frontendRoot
    try {
      if ($FreshFrontendInstall -or -not (Test-Path 'node_modules')) {
        npm ci
      }
      if (-not $SkipTests) {
        npm run lint
        npm run test
      }
      npm run build
    } finally {
      Pop-Location
    }
    & tar -C $distRoot -czf $frontendArchive .
    if ($LASTEXITCODE -ne 0) {
      throw 'Failed to create frontend artifact archive.'
    }
  }

  & scp @sshOptions $backendArchive "${ServerUser}@${ServerHost}:$remoteBackend"
  & scp @sshOptions (Join-Path $PSScriptRoot 'remote-deploy.sh') `
    "${ServerUser}@${ServerHost}:$remoteScript"
  if (-not $SkipFrontend) {
    & scp @sshOptions $frontendArchive "${ServerUser}@${ServerHost}:$remoteFrontend"
  }

  $remoteFrontendArg = if ($SkipFrontend) { '-' } else { $remoteFrontend }
  & ssh @sshOptions "${ServerUser}@${ServerHost}" `
    "bash '$remoteScript' '$remoteBackend' '$remoteFrontendArg' '$stamp' '$commit'"
  if ($LASTEXITCODE -ne 0) {
    throw 'Remote deployment failed.'
  }
} finally {
  if (Test-Path -LiteralPath $tempRoot) {
    Remove-Item -LiteralPath $tempRoot -Recurse -Force
  }
}
