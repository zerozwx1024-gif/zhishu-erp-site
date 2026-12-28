param(
  [string]$Message = 'deploy: rebuild frontend'
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$frontendRoot = Join-Path $repoRoot 'frontend'
$distRoot = Join-Path $frontendRoot 'dist'
$rootAssets = Join-Path $repoRoot 'assets'

Push-Location $frontendRoot
try {
  if (-not (Test-Path 'node_modules')) {
    npm ci
  }
  npm run build
} finally {
  Pop-Location
}

# Hashed filenames are immutable, so files from an earlier build can never be
# reused by the new index. Remove the previous artifact set before copying the
# current one; otherwise every release leaves another generation in Git.
if (Test-Path -LiteralPath $rootAssets) {
  Remove-Item -LiteralPath $rootAssets -Recurse -Force
}
Copy-Item -Path (Join-Path $distRoot '*') -Destination $repoRoot -Recurse -Force
Copy-Item -LiteralPath (Join-Path $distRoot 'index.html') `
  -Destination (Join-Path $repoRoot '404.html') -Force

git -C $repoRoot add -A -- `
  index.html 404.html assets favicon.png favicon.svg icons.svg
$pending = git -C $repoRoot diff --cached --name-only
if (-not $pending) {
  Write-Host 'No frontend artifact changes to publish.'
  exit 0
}

git -C $repoRoot commit -m $Message
git -C $repoRoot push origin HEAD
