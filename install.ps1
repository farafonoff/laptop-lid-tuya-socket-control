# Run in PowerShell:  powershell -ExecutionPolicy Bypass -File .\install.ps1
# Installs Python deps, sets lid-close to 'sleep', starts it at every logon.
# Optional: -Uninstall
param([switch]$Uninstall)
$ErrorActionPreference = "Stop"
$dir  = $PSScriptRoot
. "$PSScriptRoot\service.ps1"

if ($Uninstall) {
    Stop-Watcher; Disable-Autostart; Remove-OldTask
    Write-Host "Stopped and removed autostart."; return
}

# 1. Python venv + deps
function Test-Cmd($exe, $cmdArgs) {
    # Native stderr (e.g. the Microsoft Store 'python' stub) must not abort the script under -Stop.
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { $null = & $exe @cmdArgs --version 2>&1; return ($LASTEXITCODE -eq 0) }
    catch { return $false }
    finally { $ErrorActionPreference = $old }
}
function Find-Python {
    if ((Get-Command py -ErrorAction SilentlyContinue) -and (Test-Cmd "py" @("-3"))) { return @("py", "-3") }
    if ((Get-Command python -ErrorAction SilentlyContinue) -and (Test-Cmd "python" @())) { return @("python") }
    return $null
}
$py = Find-Python
if (-not $py) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "Python 3 not found and winget unavailable. Install Python from python.org (tick 'Add to PATH'), then re-run."
    }
    Write-Host "Installing Python 3.12 via winget..."
    winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
    # refresh PATH in this session
    $env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User")
    $py = Find-Python
    if (-not $py) { throw "Python installed but not found yet. Open a NEW PowerShell window and re-run install.ps1." }
}
if (-not (Test-Path "$dir\.venv")) {
    $extra = @($py | Select-Object -Skip 1)
    & $py[0] @extra -m venv "$dir\.venv"
}
& "$dir\.venv\Scripts\python.exe" -m pip install -q -r "$dir\requirements.txt"

# 2. Closing the lid should put the laptop to sleep (that's what triggers the socket-off).
#    0.1.x/0.2.x set it to "Do nothing"; restore Sleep.
powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 1
powercfg /setdcvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 1
powercfg /setactive SCHEME_CURRENT
Write-Host "Lid-close action set to 'Sleep' (AC + battery)."

# 3. Autostart at logon (HKCU Run key, hidden, no admin needed) and start now
Remove-OldTask
Enable-Autostart $dir
if (Test-Path "$dir\config.json") {
    Start-Watcher $dir
    Write-Host "Installed and started. Logs: $dir\lid_socket.log"
} else {
    Write-Host "Installed. Next: run .\configure.ps1 to link your socket (it starts after that)."
}
