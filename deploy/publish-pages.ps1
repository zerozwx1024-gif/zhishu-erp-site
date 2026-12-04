param(
  [string]$Message = 'deploy: rebuild frontend'
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$frontendRoot = Join-Path $repoRoot 'frontend'
$distRoot = Join-Path $frontendRoot 'dist'

Push-Location $frontendRoot
try {
  if (-not (Test-Path 'node_modules')) {
    npm ci
  }
  npm run build
} finally {
  Pop-Location
}

Copy-Item -Path (Join-Path $distRoot '*') -Destination $repoRoot -Recurse -Force
Copy-Item -LiteralPath (Join-Path $distRoot 'index.html') `
  -Destination (Join-Path $repoRoot '404.html') -Force

git -C $repoRoot add -- index.html 404.html assets favicon.png favicon.svg icons.svg
$pending = git -C $repoRoot diff --cached --name-only
if (-not $pending) {
  Write-Host 'No frontend artifact changes to publish.'
  exit 0
}

git -C $repoRoot commit -m $Message
git -C $repoRoot push origin HEAD
