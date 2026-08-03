param()

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot

$targets = @(
  (Join-Path $repoRoot "user_system/frontend/dist"),
  (Join-Path $repoRoot "user_system/frontend/.codex-logs"),
  (Join-Path $repoRoot "user_system/frontend/node_modules/.vite"),
  (Join-Path $repoRoot "frontend/dist"),
  (Join-Path $repoRoot "frontend/.codex-logs"),
  (Join-Path $repoRoot "frontend/node_modules/.vite")
)

foreach ($target in $targets) {
  if (Test-Path -LiteralPath $target) {
    Remove-Item -LiteralPath $target -Recurse -Force
    Write-Output "Removed: $target"
  }
  else {
    Write-Output "Skipped: $target"
  }
}
