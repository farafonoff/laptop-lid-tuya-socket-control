"""Windows: turn the Tuya socket OFF right before sleep/hibernate/shutdown, ON after wake/login.

(Closing the lid makes Windows sleep, which is what triggers this. The OMEN lid switch itself
does not send events to apps, so we use the suspend/resume broadcasts instead.)
Run with pythonw.exe for no console window; logs go to lid_socket.log.
"""
import ctypes, json, logging, sys, threading, time
from ctypes import wintypes
from pathlib import Path

HERE = Path(__file__).parent
logging.basicConfig(filename=HERE / "lid_socket.log", level=logging.INFO,
                    format="%(asctime)s %(message)s")
log = logging.info
sys.excepthook = lambda t, v, tb: logging.error("CRASH", exc_info=(t, v, tb))
log(f"process start (python {sys.version.split()[0]})")
import tinytuya
CFG = json.loads((HERE / "config.json").read_text())

desired = True      # awake -> socket ON
applied = None      # last state successfully pushed
lock = threading.Lock()
wake = threading.Event()

def push(on: bool, timeout: float) -> bool:
    try:
        d = tinytuya.OutletDevice(CFG["device_id"], CFG["ip"], CFG["local_key"])
        d.set_version(CFG.get("version", 3.4))
        d.set_socketTimeout(timeout)
        d.set_socketRetryLimit(1)
        r = d.set_status(on, CFG.get("switch_dps", 1))
        if r and "Error" not in r:
            return True
        log(f"tuya error: {r}")
    except Exception as e:
        log(f"tuya exception: {e}")
    return False

def apply(want: bool, timeout: float = 5) -> bool:
    global applied
    with lock:
        if want == applied:
            return True
        t0 = time.time()
        if push(want, timeout):
            applied = want
            log(f"socket -> {'ON' if want else 'OFF'} ({time.time()-t0:.2f}s)")
            return True
        return False

def worker():
    # converges to `desired`; retries quickly while pending (e.g. Wi-Fi not back yet after wake)
    while True:
        wake.wait(timeout=30 if desired == applied else 3)
        wake.clear()
        if desired != applied:
            apply(desired)

# ---- hidden window to receive power / session broadcasts
WM_POWERBROADCAST, WM_QUERYENDSESSION, WM_ENDSESSION, WM_DESTROY = 0x218, 0x11, 0x16, 0x2
PBT_APMSUSPEND, PBT_APMRESUMESUSPEND, PBT_APMRESUMEAUTOMATIC = 0x4, 0x7, 0x12
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HANDLE),
                ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HANDLE),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]

u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
k32.GetModuleHandleW.restype = wintypes.HMODULE
k32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
u32.DefWindowProcW.restype = LRESULT
u32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
u32.CreateWindowExW.restype = wintypes.HWND
u32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HANDLE,
    wintypes.HINSTANCE, wintypes.LPVOID]
u32.RegisterClassW.argtypes = [ctypes.c_void_p]
u32.GetMessageW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.UINT]
u32.TranslateMessage.argtypes = [ctypes.c_void_p]
u32.DispatchMessageW.argtypes = [ctypes.c_void_p]

def go_to_sleep(reason):
    global desired
    log(reason)
    desired = False
    apply(False, timeout=2)   # Windows only waits ~2s for this handler

def on_message(hwnd, msg, wparam, lparam):
    global desired
    try:
        if msg == WM_POWERBROADCAST:
            if wparam == PBT_APMSUSPEND:
                go_to_sleep("suspend -> turning socket off")
                return 1
            if wparam in (PBT_APMRESUMEAUTOMATIC, PBT_APMRESUMESUSPEND):
                log("resume -> turning socket on")
                desired = True
                wake.set()
                return 1
        elif msg == WM_QUERYENDSESSION:
            return 1
        elif msg == WM_ENDSESSION and wparam:
            go_to_sleep("logoff/shutdown -> turning socket off")
            return 0
        elif msg == WM_DESTROY:
            u32.PostQuitMessage(0)
            return 0
    except Exception:
        logging.exception("handler error")
    return u32.DefWindowProcW(hwnd, msg, wparam, lparam)

def main():
    threading.Thread(target=worker, daemon=True).start()
    wake.set()  # initial state: awake -> ON
    proc = WNDPROC(on_message)  # keep reference alive
    hinst = k32.GetModuleHandleW(None)
    wc = WNDCLASS(lpfnWndProc=proc, hInstance=hinst, lpszClassName="LidSocketWnd")
    if not u32.RegisterClassW(ctypes.byref(wc)):
        raise ctypes.WinError()
    hwnd = u32.CreateWindowExW(0, "LidSocketWnd", "LidSocket", 0, 0, 0, 0, 0, None, None, hinst, None)
    if not hwnd:
        raise ctypes.WinError()
    log("started, waiting for sleep/wake events")
    msg = wintypes.MSG()
    while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        u32.TranslateMessage(ctypes.byref(msg))
        u32.DispatchMessageW(ctypes.byref(msg))

if __name__ == "__main__":
    main()
