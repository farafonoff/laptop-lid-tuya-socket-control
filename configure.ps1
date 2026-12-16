# Run in PowerShell:  powershell -ExecutionPolicy Bypass -File .\configure.ps1
# Links your Tuya socket: runs the tinytuya wizard (Tuya cloud keys -> devices.json),
# lets you pick the socket + tests it (-> config.json), then restarts the background watcher.
$ErrorActionPreference = "Stop"
$dir = $PSScriptRoot
. "$dir\service.ps1"
$venvPy = "$dir\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) { throw "Run .\install.ps1 first." }
Set-Location $dir

if ((Test-Path "$dir\devices.json") -and ((Read-Host "devices.json exists. Reuse it? (Y/n)") -notmatch '^[nN]')) {
    Write-Host "Reusing devices.json."
} else {
    Write-Host @"

The wizard needs Tuya IoT Cloud keys (one-time). See README 'Get Tuya keys'.
Choose the data center matching your Smart Life account (e.g. 'eu').
"@
    & $venvPy -m tinytuya wizard
    if (-not (Test-Path "$dir\devices.json")) { throw "Wizard did not produce devices.json." }
}

& $venvPy "$dir\setup_device.py" @args
if (-not (Test-Path "$dir\config.json")) { throw "config.json not created." }

Start-Watcher $dir
Enable-Autostart $dir
Write-Host "Watcher (re)started. Close/open the lid to try it. Log: $dir\lid_socket.log"
