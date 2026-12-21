"""Socket control: Tuya LAN first, Tuya cloud as fallback. Platform independent."""
import json, logging, threading, time
from pathlib import Path
import tinytuya

log = logging.info

class SocketController:
    def __init__(self, cfg: dict, base_dir: Path):
        self.cfg = cfg
        self.lock = threading.Lock()
        self.applied = None      # last state successfully pushed
        self._cloud = None
        self._cloud_cfg = self._load_cloud_cfg(base_dir)
        log("cloud fallback " + ("enabled" if self._cloud_cfg else "disabled (no tinytuya.json / cloud config)"))

    @staticmethod
    def _load_cloud_cfg(base_dir):
        p = Path(base_dir) / "tinytuya.json"   # written by `python -m tinytuya wizard`
        try:
            d = json.loads(p.read_text())
            if d.get("apiKey") and d.get("apiSecret") and d.get("apiRegion"):
                return d
        except (OSError, ValueError):
            pass
        return None

    def push_local(self, on: bool, timeout: float) -> bool:
        d = None
        try:
            d = tinytuya.OutletDevice(self.cfg["device_id"], self.cfg["ip"], self.cfg["local_key"])
            d.set_version(self.cfg.get("version", 3.4))
            d.set_socketTimeout(timeout)
            d.set_socketRetryLimit(1)
            r = d.set_status(on, self.cfg.get("switch_dps", 1))
            if r and "Error" not in r:
                return True
            log(f"local error: {r}")
        except Exception as e:
            log(f"local exception: {e}")
        finally:
            if d is not None:
                try: d.close()
                except Exception: pass
        return False

    def _get_cloud(self):
        if self._cloud is None:
            c = self._cloud_cfg
            cloud = tinytuya.Cloud(apiRegion=c["apiRegion"], apiKey=c["apiKey"],
                                   apiSecret=c["apiSecret"], apiDeviceID=c.get("apiDeviceID", ""))
            if not getattr(cloud, "token", None):
                raise RuntimeError(f"cloud login failed: {getattr(cloud, 'error', None)}")
            self._cloud = cloud
        return self._cloud

    def warm_cloud(self):
        """Fetch the cloud token ahead of time so a fallback during suspend is one round trip."""
        if self._cloud_cfg:
            try:
                self._get_cloud(); log("cloud token ready")
            except Exception as e:
                log(f"cloud warm-up failed: {e}")

    def push_cloud(self, on: bool) -> bool:
        if not self._cloud_cfg:
            return False
        try:
            code = self.cfg.get("cloud_switch_code", "switch_1")
            r = self._get_cloud().sendcommand(self.cfg["device_id"],
                                              {"commands": [{"code": code, "value": on}]})
            if r and r.get("success"):
                return True
            log(f"cloud error: {r}")
        except Exception as e:
            log(f"cloud exception: {e}")
        return False

    def apply(self, want: bool, local_timeout: float = 3.0) -> bool:
        with self.lock:
            if want == self.applied:
                return True
            t0 = time.time()
            via = "local" if self.push_local(want, local_timeout) else ("cloud" if self.push_cloud(want) else None)
            if via:
                self.applied = want
                log(f"socket -> {'ON' if want else 'OFF'} via {via} ({time.time()-t0:.2f}s)")
                return True
            return False
