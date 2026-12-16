"""One-time setup: find the socket on your LAN, write config.json, test it.

Local keys come from the Tuya IoT Cloud (one-time). If you don't have them yet, run:
    python -m tinytuya wizard
(needs Tuya IoT project Access ID/Secret + a device ID linked to your Smart Life app).
It produces devices.json, which this script reads.
"""
import argparse, concurrent.futures as cf, json, socket, sys, time
from pathlib import Path
import tinytuya

HERE = Path(__file__).parent

def local_prefix(arg):
    if arg:
        return arg.rstrip(".")
    c = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    c.connect(("8.8.8.8", 80))  # no traffic sent; just picks the default-route IP
    return c.getsockname()[0].rsplit(".", 1)[0]

def probe_6668(prefix):
    """Fallback when UDP broadcast fails (VPN, odd routing): find hosts with Tuya port open."""
    def chk(i):
        ip = f"{prefix}.{i}"
        c = socket.socket(); c.settimeout(0.7)
        try:
            c.connect((ip, 6668)); return ip
        except OSError:
            return None
        finally:
            c.close()
    with cf.ThreadPoolExecutor(64) as ex:
        return [ip for ip in ex.map(chk, range(1, 255)) if ip]

def identify(devices, ips):
    """Match devices.json entries to IPs by actually talking to them with the local key."""
    res = {}
    for d in devices:
        for ip in ips:
            for ver in (3.4, 3.3, 3.5, 3.1):
                dev = tinytuya.OutletDevice(d["id"], ip, d["key"], version=ver)
                dev.set_socketTimeout(3); dev.set_socketRetryLimit(1)
                st = dev.status()
                if st and "dps" in st:
                    res[d["id"]] = (ip, {"version": ver}); break
            if d["id"] in res: break
    return res

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--subnet", help="e.g. 192.168.1 (default: from default route)")
    args = ap.parse_args()
    devs_file = HERE / "devices.json"
    if not devs_file.exists():
        sys.exit("devices.json not found. Run `python -m tinytuya wizard` here first "
                 "(see docstring), then re-run this script.")
    devices = json.loads(devs_file.read_text())
    print("Scanning LAN for Tuya devices (~10s)...")
    found = tinytuya.deviceScan(False, 10)  # {ip: {gwId, version, ...}}
    by_id = {v.get("gwId"): (ip, v) for ip, v in found.items()}
    if not by_id:
        prefix = local_prefix(args.subnet)
        print(f"Broadcast found nothing; probing {prefix}.0/24 for port 6668...")
        ips = probe_6668(prefix)
        print("  Tuya-port hosts:", ips)
        by_id = identify(devices, ips)

    print("\nDevices from your Tuya account:")
    for i, d in enumerate(devices):
        ip = by_id.get(d["id"], (None,))[0]
        print(f"  [{i}] {d['name']}  id={d['id']}  lan_ip={ip or 'NOT FOUND on LAN'}")
    d = devices[int(input("\nPick the subwoofer socket number: "))]
    ip, info = by_id.get(d["id"], (None, {}))
    ip = ip or input("IP not found by scan, enter it manually: ").strip()
    version = float(info.get("version", 3.4))

    cfg = {"device_id": d["id"], "ip": ip, "local_key": d["key"],
           "version": version, "switch_dps": 1}
    (HERE / "config.json").write_text(json.dumps(cfg, indent=2))
    print("Wrote config.json. Testing: OFF -> ON -> OFF ...")

    dev = tinytuya.OutletDevice(cfg["device_id"], ip, cfg["local_key"])
    dev.set_version(version)
    for state in (False, True, False):
        print(" ", "ON" if state else "OFF", dev.set_status(state, 1))
        time.sleep(2)
    print("Done. If you heard clicks, setup works. Tip: reserve this IP in your router (DHCP).")

if __name__ == "__main__":
    main()
