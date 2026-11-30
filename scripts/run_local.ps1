# Windows local run without Docker Desktop.
# Usage (PowerShell, repo root):  powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python -m pip install -q -r requirements-dev.txt
if (-not (Test-Path app\static\index.html)) {
  Push-Location frontend
  npm ci --no-audit --no-fund
  $env:NEXT_TELEMETRY_DISABLED = "1"
  npm run build
  Pop-Location
  if (Test-Path app\static) { Remove-Item -Recurse -Force app\static }
  Copy-Item -Recurse frontend\out app\static
}
Write-Host "Ledgerline on http://localhost:8000  (replay mode unless LIVE_CALLS_ENABLED=true in .env)"
.\.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
