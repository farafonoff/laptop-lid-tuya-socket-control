# Laptop lid → Tuya socket

Windows automation: **close the laptop lid → a Tuya smart socket turns ON** (e.g. a subwoofer),
**open the lid → OFF**. Uses the Tuya LAN protocol via [tinytuya](https://github.com/jasonacox/tinytuya)
(works offline, ~instant). Lid events come from a Windows power notification, no polling.

## Install

1. Download and unzip the latest release (or clone this repo).
2. In PowerShell, in that folder:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install.ps1
   ```
   Installs Python 3.12 via `winget` if missing, creates a venv, installs deps, sets
   *lid close = Do nothing* (otherwise Windows sleeps and the sound stops), and registers a
   hidden scheduled task `LidSocketControl` (starts at logon, auto-restarts).
3. Link your socket:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\configure.ps1
   ```
   Runs the tinytuya wizard, scans your LAN, lets you pick the socket, and toggles it
   OFF → ON → OFF as a test. Then the background task is (re)started.

Logs: `lid_socket.log`. Uninstall: `.\install.ps1 -Uninstall`.

## Get Tuya keys (one-time)

Local control needs a per-device *local key*, which only the Tuya cloud has.

1. Sign up at <https://iot.tuya.com>.
2. **Cloud → Development → Create Cloud Project**: Industry *Smart Home*, Development Method *Smart Home*,
   and the **data center for your Smart Life account**. Accounts registered in Russia are served from
   Central Europe (`eu`); if devices don't show up, try `eu-w` with a new project (it can't be changed later).
3. Subscribe to the free **IoT Core** and **Authorization Token Management** APIs if asked.
4. Project **Overview**: copy *Access ID* and *Access Secret*.
5. **Devices → Link App Account → Add App Account**, scan the QR code with the Smart Life app
   (*Me → scan icon*). Copy any device ID from the list.
6. `configure.ps1` asks for these. `devices.json` / `config.json` contain secrets; never commit or share them.

## Notes

- Reserve the socket's IP in your router (DHCP reservation); the saved IP is used directly.
- Behaviour reversed (socket ON when lid open)? Set `"invert": true` in `config.json`, then restart the task
  (`Stop-ScheduledTask LidSocketControl; Start-ScheduledTask LidSocketControl`). `lid_socket.log` shows the raw lid value per event.
- Socket switch isn't datapoint 1? Edit `switch_dps` in `config.json`.
- If the LAN broadcast scan finds nothing (VPN, odd routing), `setup_device.py` falls back to probing
  port 6668 across the subnet; pass `--subnet 192.168.1` to override detection.
- Lid state is read through `GUID_LIDSWITCH_STATE_CHANGE`; the script is pure `ctypes`.
- Status: written without access to a Windows machine at the time; please report issues.
