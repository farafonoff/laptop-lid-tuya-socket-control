"""Diagnostic: prints Windows power events live. Run in a console, then:
   close/open the lid, plug/unplug the charger, let the screen turn off.
Stop with Ctrl+C (or close the window)."""
import ctypes, sys, time
from ctypes import wintypes

GUIDS = {
    "LIDSWITCH_STATE_CHANGE": "{BA3E0F4D-B817-4094-A86D-D67B7C6C4F3C}",
    "CONSOLE_DISPLAY_STATE":  "{6FE69556-704A-47A0-8F24-C28D936FDA47}",
    "MONITOR_POWER_ON":       "{02731015-4510-4526-99E6-E5A17EBD1AEA}",
    "ACDC_POWER_SOURCE":      "{5D3E9A59-E9D5-4B00-A6BD-FF34FF516548}",
}
class GUID(ctypes.Structure):
    _fields_ = [("D1", wintypes.DWORD), ("D2", wintypes.WORD), ("D3", wintypes.WORD), ("D4", ctypes.c_ubyte * 8)]
class PBS(ctypes.Structure):
    _fields_ = [("PowerSetting", GUID), ("DataLength", wintypes.DWORD), ("Data", ctypes.c_ubyte * 4)]
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HANDLE),
                ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HANDLE),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]
u32, k32, ole = ctypes.windll.user32, ctypes.windll.kernel32, ctypes.windll.ole32
k32.GetModuleHandleW.restype = wintypes.HMODULE; k32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
u32.DefWindowProcW.restype = LRESULT
u32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
u32.CreateWindowExW.restype = wintypes.HWND
u32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HANDLE, wintypes.HINSTANCE, wintypes.LPVOID]
u32.RegisterPowerSettingNotification.restype = wintypes.HANDLE
u32.RegisterPowerSettingNotification.argtypes = [wintypes.HANDLE, ctypes.POINTER(GUID), wintypes.DWORD]
ole.CLSIDFromString.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(GUID)]

NAMES = {}
PBT = {0x4: "APMSUSPEND", 0x7: "APMRESUMESUSPEND", 0x12: "APMRESUMEAUTOMATIC", 0xA: "APMPOWERSTATUSCHANGE", 0x8013: "POWERSETTINGCHANGE"}
def say(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)

def on_message(hwnd, msg, wparam, lparam):
    try:
        if msg == 0x218:  # WM_POWERBROADCAST
            if wparam == 0x8013:
                s = ctypes.cast(lparam, ctypes.POINTER(PBS)).contents
                val = int.from_bytes(bytes(s.Data)[:max(1, min(4, s.DataLength))], "little")
                say("EVENT", NAMES.get(s.PowerSetting.D1, hex(s.PowerSetting.D1)), "value =", val)
            else:
                say("EVENT power broadcast", PBT.get(wparam, hex(wparam)))
            return 1
    except Exception as e:
        say("ERROR in handler:", repr(e))
    return u32.DefWindowProcW(hwnd, msg, wparam, lparam)

def main():
    say("python", sys.version.split()[0], "- registering...")
    proc = WNDPROC(on_message)
    hinst = k32.GetModuleHandleW(None)
    wc = WNDCLASS(lpfnWndProc=proc, hInstance=hinst, lpszClassName="LidDiagWnd")
    if not u32.RegisterClassW(ctypes.byref(wc)): raise ctypes.WinError()
    hwnd = u32.CreateWindowExW(0, "LidDiagWnd", "d", 0, 0, 0, 0, 0, None, None, hinst, None)
    if not hwnd: raise ctypes.WinError()
    for name, g in GUIDS.items():
        guid = GUID(); ole.CLSIDFromString(g, ctypes.byref(guid)); NAMES[guid.D1] = name
        h = u32.RegisterPowerSettingNotification(hwnd, ctypes.byref(guid), 0)
        say("register", name, "->", "OK" if h else f"FAILED (winerror {ctypes.GetLastError()})")
    say("waiting; close/open lid, plug/unplug charger. Ctrl+C to quit.")
    msg = wintypes.MSG()
    while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        u32.TranslateMessage(ctypes.byref(msg)); u32.DispatchMessageW(ctypes.byref(msg))
    say("message loop ended")

if __name__ == "__main__":
    main()
