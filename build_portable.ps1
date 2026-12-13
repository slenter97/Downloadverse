# Build portabile di GDownloader (un solo file .exe).
# Uso: powershell -ExecutionPolicy Bypass -File .\build_portable.ps1
# Con -OneDir produce la versione a cartella (avvio rapido) usata dal setup MSI.
param([switch]$OneDir)
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

python -m py_compile downloader.py
if ($LASTEXITCODE -ne 0) { throw "py_compile fallito" }

if ($OneDir) {
    $layout = @("--onedir", "--distpath", "build\installer")
} else {
    # L'exe singolo si scompatta a ogni avvio: intanto mostra una schermata.
    $layout = @("--onefile", "--splash", "assets\splash.png")
}

python -m PyInstaller --noconfirm --clean @layout --windowed `
    --name DOWNLOADVERSE `
    --icon assets\downloadverse.ico `
    --version-file version_info.txt `
    --add-data "assets\downloadverse.png;." `
    --add-data "assets\downloadverse.ico;." `
    --collect-all libtorrent `
    --collect-all curl_cffi `
    --collect-all pystray `
    --collect-all PIL `
    --collect-all browser_cookie3 `
    --collect-all Cryptodome `
    --collect-all lz4 `
    --collect-all shadowcopy `
    --collect-all wmi `
    --hidden-import Crypto.Cipher.AES `
    --hidden-import certifi `
    --hidden-import fluid_scrollbar `
    --hidden-import ui_render `
    --hidden-import requests `
    --hidden-import win32com.client `
    --hidden-import pythoncom `
    --hidden-import pywintypes `
    downloader.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller fallito" }

Write-Host ""
Write-Host "Build completata" -ForegroundColor Green
