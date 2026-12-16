"""Windows: lid closed -> Tuya socket ON, lid open -> OFF.

Event-driven via GUID_LIDSWITCH_STATE_CHANGE (pure ctypes, no pywin32).
Run with pythonw.exe for no console window; logs go to lid_socket.log.
"""
import ctypes, json, logging, sys, threading, time
from ctypes import wintypes
from pathlib import Path

HERE = Path(__file__).parent
logging.basicConfig(filename=HERE / "lid_socket.log", level=logging.INFO,
                    format="%(asctime)s %(message)s")
log = logging.info
# pythonw has no console: make sure any crash (even import errors) lands in the log
sys.excepthook = lambda t, v, tb: logging.error("CRASH", exc_info=(t, v, tb))
log(f"process start (python {sys.version.split()[0]}, exe {sys.executable})")
import tinytuya
CFG = json.loads((HERE / "config.json").read_text())

# ---- Tuya worker: always converges to the latest desired state, retries on failure
desired = None
applied = None
wake = threading.Event()

def push(on: bool) -> bool:
    try:
        d = tinytuya.OutletDevice(CFG["device_id"], CFG["ip"], CFG["local_key"])
        d.set_version(CFG.get("version", 3.4))
        d.set_socketTimeout(5)
        r = d.set_status(on, CFG.get("switch_dps", 1))
        if r and "Error" not in r:
            return True
        log(f"tuya error: {r}")
    except Exception as e:
        log(f"tuya exception: {e}")
    return False

def worker():
    global applied
    while True:
        wake.wait(timeout=10)  # also re-checks every 10s so failures are retried
        wake.clear()
        want = desired
        if want is not None and want != applied:
            if push(want):
                applied = want
                log(f"socket -> {'ON' if want else 'OFF'}")

# ---- Lid notification window
WM_POWERBROADCAST, PBT_POWERSETTINGCHANGE, WM_DESTROY = 0x218, 0x8013, 0x2
GUID_LIDSWITCH = "{BA3E0F4D-B817-4094-A86D-D67B7C6C4F3C}"

class GUID(ctypes.Structure):
    _fields_ = [("D1", wintypes.DWORD), ("D2", wintypes.WORD),
                ("D3", wintypes.WORD), ("D4", ctypes.c_ubyte * 8)]

class PBS(ctypes.Structure):
    _fields_ = [("PowerSetting", GUID), ("DataLength", wintypes.DWORD),
                ("Data", ctypes.c_ubyte * 4)]

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT,
                             wintypes.WPARAM, wintypes.LPARAM)

class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HANDLE),
                ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HANDLE),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]

u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
k32.GetModuleHandleW.restype = wintypes.HMODULE
k32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
u32.RegisterClassW.argtypes = [ctypes.c_void_p]
u32.GetMessageW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.UINT]
u32.TranslateMessage.argtypes = [ctypes.c_void_p]
u32.DispatchMessageW.argtypes = [ctypes.c_void_p]
u32.DefWindowProcW.restype = LRESULT
u32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
u32.CreateWindowExW.restype = wintypes.HWND
u32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR,
    wintypes.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HANDLE, wintypes.HINSTANCE, wintypes.LPVOID]
u32.RegisterPowerSettingNotification.restype = wintypes.HANDLE
u32.RegisterPowerSettingNotification.argtypes = [wintypes.HANDLE, ctypes.POINTER(GUID), wintypes.DWORD]
ctypes.windll.ole32.CLSIDFromString.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(GUID)]

def on_message(hwnd, msg, wparam, lparam):
    global desired
    if msg == WM_POWERBROADCAST and wparam == PBT_POWERSETTINGCHANGE:
        s = ctypes.cast(lparam, ctypes.POINTER(PBS)).contents
        raw = s.Data[0]
        closed = (raw == 0)  # documented: 0 = closed, 1 = open
        want_on = closed != bool(CFG.get("invert", False))
        log(f"lid event raw={raw} ({'closed' if closed else 'open'}), invert={CFG.get('invert', False)} -> want socket {'ON' if want_on else 'OFF'}")
        desired = want_on
        wake.set()
        return 0
    if msg == WM_DESTROY:
        u32.PostQuitMessage(0)
        return 0
    return u32.DefWindowProcW(hwnd, msg, wparam, lparam)

def main():
    threading.Thread(target=worker, daemon=True).start()
    proc = WNDPROC(on_message)  # keep reference alive
    hinst = k32.GetModuleHandleW(None)
    wc = WNDCLASS(lpfnWndProc=proc, hInstance=hinst, lpszClassName="LidSocketWnd")
    u32.RegisterClassW(ctypes.byref(wc))
    hwnd = u32.CreateWindowExW(0, "LidSocketWnd", "LidSocket", 0, 0, 0, 0, 0,
                               None, None, hinst, None)
    if not hwnd:
        raise ctypes.WinError()
    guid = GUID()
    ctypes.windll.ole32.CLSIDFromString(GUID_LIDSWITCH, ctypes.byref(guid))
    if not u32.RegisterPowerSettingNotification(hwnd, ctypes.byref(guid), 0):  # 0 = DEVICE_NOTIFY_WINDOW_HANDLE
        raise ctypes.WinError()
    log("started, waiting for lid events")
    msg = wintypes.MSG()
    while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        u32.TranslateMessage(ctypes.byref(msg))
        u32.DispatchMessageW(ctypes.byref(msg))

if __name__ == "__main__":
    main()
