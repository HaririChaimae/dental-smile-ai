$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$RuntimeFile = Join-Path $ProjectRoot '.runtime.json'
if (-not (Test-Path -LiteralPath $RuntimeFile)) { Write-Host 'Aucun lancement enregistré.'; exit }
$Runtime = Get-Content -LiteralPath $RuntimeFile -Raw | ConvertFrom-Json
foreach ($ProcessId in @($Runtime.backend,$Runtime.frontend)) {
    $ProcessInfo = Get-CimInstance Win32_Process -Filter "ProcessId=$ProcessId" -ErrorAction SilentlyContinue
    if (-not $ProcessInfo) { continue }
    if ($ProcessInfo.CommandLine -like '*backend.app.main:app*' -or $ProcessInfo.CommandLine -like "*$ProjectRoot*next*dev*") {
        Stop-Process -Id $ProcessId
    } else { Write-Warning "Processus $ProcessId différent du lancement enregistré : non arrêté." }
}
Remove-Item -LiteralPath $RuntimeFile
