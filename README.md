# Laptop sleep/wake → Tuya socket

Windows automation: **before the laptop sleeps (e.g. you close the lid) a Tuya smart socket turns OFF**
(e.g. a subwoofer), and it turns **ON** again when the laptop wakes / you log in. Shutdown and logoff also
switch it off. Uses the Tuya LAN protocol via [tinytuya](https://github.com/jasonacox/tinytuya)
(works offline, fast). It listens to Windows' suspend/resume broadcasts rather than the lid switch, because
some laptops (e.g. HP OMEN 16) never report lid events to apps.

## Install

1. Download and unzip the latest release (or clone this repo).
2. In PowerShell, in that folder:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install.ps1
   ```
   Installs Python 3.12 via `winget` if missing, creates a venv, installs deps, sets
   *lid close = Sleep*, and adds a
   per-user autostart entry (HKCU Run key) and starts the hidden watcher.
3. Link your socket:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\configure.ps1
   ```
   Runs the tinytuya wizard, scans your LAN, lets you pick the socket, and toggles it
   OFF → ON → OFF as a test. Then the background watcher is (re)started.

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

## Cloud fallback

If the LAN call fails (plug unreachable, Wi-Fi quirks), the watcher retries through the Tuya cloud.
It uses the keys the wizard already saved in `tinytuya.json` (same folder); no extra setup. If that file is
missing, the fallback is simply disabled and the log says so. `lid_socket.log` shows `via local` / `via cloud`.
The socket's switch code defaults to `switch_1`; override with `"cloud_switch_code"` in `config.json`.
Note the Tuya IoT Core free trial must be renewed periodically (Cloud → Cloud Services → Extend trial).
If you regenerate the Access Secret, update `apiSecret` in `tinytuya.json` (or re-run the wizard).

## Notes

- Reserve the socket's IP in your router (DHCP reservation); the saved IP is used directly.
- The OFF command must finish within ~2 s of Windows announcing sleep; local LAN control normally takes well under 1 s.
  `lid_socket.log` shows each suspend/resume and how long the call took.
- Socket switch isn't datapoint 1? Edit `switch_dps` in `config.json`.
- If the LAN broadcast scan finds nothing (VPN, odd routing), `setup_device.py` falls back to probing
  port 6668 across the subnet; pass `--subnet 192.168.1` to override detection.
- Pure `ctypes`, no pywin32. `diagnose_lid.py` prints raw Windows power events if you need to debug.
- Status: written without access to a Windows machine at the time; please report issues.
