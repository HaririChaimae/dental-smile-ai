param([switch]$SkipInstall)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $ProjectRoot
if (-not (Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) { python -m venv .venv }
if (-not $SkipInstall) {
    & '.\.venv\Scripts\python.exe' -m pip install -r backend/requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Installation Python échouée.' }
    Push-Location -LiteralPath frontend
    try { npm.cmd ci --no-audit --no-fund; if ($LASTEXITCODE -ne 0) { throw 'Installation frontend échouée.' } }
    finally { Pop-Location }
}
foreach ($Port in 3000,8000) {
    if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
        throw "Le port $Port est déjà utilisé. Vérifiez le serveur existant avant de relancer."
    }
}
New-Item -ItemType Directory -Force -Path logs | Out-Null
$PythonPath = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
$Backend = Start-Process -FilePath $PythonPath -ArgumentList '-m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log' -WorkingDirectory $ProjectRoot -WindowStyle Hidden -RedirectStandardOutput 'logs\backend.log' -RedirectStandardError 'logs\backend-error.log' -PassThru
$NextPath = Join-Path $ProjectRoot 'frontend\node_modules\next\dist\bin\next'
$Frontend = Start-Process -FilePath (Get-Command node.exe).Source -ArgumentList "`"$NextPath`" dev --hostname 127.0.0.1 --port 3000" -WorkingDirectory (Join-Path $ProjectRoot 'frontend') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $ProjectRoot 'logs\frontend.log') -RedirectStandardError (Join-Path $ProjectRoot 'logs\frontend-error.log') -PassThru
@{backend=$Backend.Id;frontend=$Frontend.Id;root=$ProjectRoot} | ConvertTo-Json | Set-Content -LiteralPath '.runtime.json'
Write-Host 'Dental Smile : http://localhost:3000'
Write-Host 'Administration : http://localhost:3000/admin'
