# Build del setup MSI di DOWNLOADVERSE.
# Uso: powershell -ExecutionPolicy Bypass -File .\build_installer.ps1
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$versionMatch = Select-String -Path ".\downloader.py" -Pattern '^APP_VERSION = "([^"]+)"' |
    Select-Object -First 1
if (-not $versionMatch) { throw "APP_VERSION non trovata in downloader.py" }
$version = $versionMatch.Matches[0].Groups[1].Value

# Il setup installa la versione a cartella, che si avvia molto più in fretta.
& "$PSScriptRoot\build_portable.ps1" -OneDir
$appDir = "$PSScriptRoot\build\installer\DOWNLOADVERSE"
if (-not (Test-Path "$appDir\DOWNLOADVERSE.exe")) { throw "Build a cartella non riuscita" }
New-Item -ItemType Directory -Force dist | Out-Null

wix build installer.wxs -arch x64 `
    -d Version=$version `
    -d AppDir=$appDir `
    -o "dist\DOWNLOADVERSE-$version.msi"
if ($LASTEXITCODE -ne 0) { throw "Build MSI fallita" }

Write-Host ""
Write-Host "Setup MSI completato: $PSScriptRoot\dist\DOWNLOADVERSE-$version.msi" -ForegroundColor Green
