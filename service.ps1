# Shared helpers (dot-sourced by install.ps1 / configure.ps1). Not meant to be run directly.
$script:RunKey  = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$script:RunName = "LidSocketControl"

function Stop-Watcher {
    Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like "*lid_socket.py*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}
function Start-Watcher($dir) {
    Stop-Watcher
    Start-Process "$dir\.venv\Scripts\pythonw.exe" -ArgumentList "`"$dir\lid_socket.py`"" `
        -WorkingDirectory $dir -WindowStyle Hidden
}
function Enable-Autostart($dir) {
    Set-ItemProperty $script:RunKey -Name $script:RunName `
        -Value "`"$dir\.venv\Scripts\pythonw.exe`" `"$dir\lid_socket.py`""
}
function Disable-Autostart {
    Remove-ItemProperty $script:RunKey -Name $script:RunName -ErrorAction SilentlyContinue
}
function Remove-OldTask {  # v0.1.x used a scheduled task, which failed with 0x800710E0 on some PCs
    if (Get-ScheduledTask -TaskName $script:RunName -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $script:RunName -Confirm:$false -ErrorAction SilentlyContinue
    }
}
