param(
  [Parameter(Mandatory = $true)]
  [string]$SiteRepo,
  [string]$Message = 'deploy: rebuild frontend from cloud source'
)

$ErrorActionPreference = 'Stop'
$cloudRoot = Split-Path -Parent $PSScriptRoot
$frontendRoot = Join-Path $cloudRoot 'frontend'
$distRoot = Join-Path $frontendRoot 'dist'
$siteRoot = (Resolve-Path -LiteralPath $SiteRepo).Path

if (-not (Test-Path (Join-Path $siteRoot '.git'))) {
  throw "SiteRepo is not a Git repository: $siteRoot"
}

Push-Location $frontendRoot
try {
  if (-not (Test-Path 'node_modules')) {
    npm ci
  }
  npm run build
} finally {
  Pop-Location
}

Copy-Item -Path (Join-Path $distRoot '*') -Destination $siteRoot -Recurse -Force
Copy-Item -LiteralPath (Join-Path $distRoot 'index.html') `
  -Destination (Join-Path $siteRoot '404.html') -Force

git -C $siteRoot add -- index.html 404.html assets favicon.svg icons.svg
$pending = git -C $siteRoot diff --cached --name-only
if (-not $pending) {
  Write-Host 'No frontend artifact changes to publish.'
  exit 0
}

git -C $siteRoot commit -m $Message
git -C $siteRoot push origin HEAD
