"""The icon next to the clock. Tray(text, clicked) shows it, close() takes it away. It has a thread of its own; clicked() is called there."""
import os, tempfile, threading, ctypes as C
from ctypes import wintypes as W
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); u, s, k = C.WinDLL('user32', use_last_error=True), C.WinDLL('shell32'), C.WinDLL('kernel32'); LR = C.c_ssize_t; PROC = C.WINFUNCTYPE(LR, W.HWND, W.UINT, W.WPARAM, W.LPARAM); CLICK = 0x8001
class WC(C.Structure): _fields_ = [('style', W.UINT), ('proc', PROC), ('a', C.c_int), ('b', C.c_int), ('inst', W.HINSTANCE), ('icon', W.HANDLE), ('cursor', W.HANDLE), ('back', W.HANDLE), ('menu', W.LPCWSTR), ('name', W.LPCWSTR)]
class NI(C.Structure): _fields_ = [('size', W.DWORD), ('hwnd', W.HWND), ('id', W.UINT), ('flags', W.UINT), ('msg', W.UINT), ('icon', W.HANDLE), ('tip', W.WCHAR * 128), ('state', W.DWORD), ('mask', W.DWORD), ('info', W.WCHAR * 256), ('version', W.UINT), ('title', W.WCHAR * 64), ('iflags', W.DWORD), ('guid', C.c_byte * 16), ('balloon', W.HANDLE)]
for f, r, a in ((u.DefWindowProcW, LR, [W.HWND, W.UINT, W.WPARAM, W.LPARAM]), (u.CreateWindowExW, W.HWND, [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, C.c_int, C.c_int, C.c_int, C.c_int, W.HWND, W.HMENU, W.HINSTANCE, C.c_void_p]), (u.LoadImageW, W.HANDLE, [W.HINSTANCE, W.LPCWSTR, W.UINT, C.c_int, C.c_int, W.UINT]), (u.PostMessageW, W.BOOL, [W.HWND, W.UINT, W.WPARAM, W.LPARAM]), (u.DestroyWindow, W.BOOL, [W.HWND]), (u.GetMessageW, C.c_int, [C.c_void_p, W.HWND, W.UINT, W.UINT]), (u.DispatchMessageW, LR, [C.c_void_p]), (s.Shell_NotifyIconW, W.BOOL, [W.DWORD, C.c_void_p]), (k.GetModuleHandleW, W.HMODULE, [W.LPCWSTR])): f.restype, f.argtypes = r, a
def picture():  # the orange cursor as an icon
    im = Image.open(os.path.join(HERE, 'arrow.png')).convert('RGBA'); l, t, r, b = im.getchannel('A').point(lambda v: 255 if v > 90 else 0).getbbox(); n = max(r - l, b - t); x, y = (l + r - n) // 2, (t + b - n) // 2
    f, file = tempfile.mkstemp('.ico'); os.close(f)
    try: im.crop((x, y, x + n, y + n)).resize((64, 64), Image.LANCZOS).save(file, sizes=[(16, 16), (24, 24), (32, 32), (48, 48)]); return u.LoadImageW(None, file, 1, u.GetSystemMetrics(49), u.GetSystemMetrics(50), 0x10)
    finally: os.remove(file)
class Tray:
    def __init__(t, text, clicked): t.text, t.clicked, t.hwnd = text, clicked, None; t.up = threading.Event(); t.thread = threading.Thread(target=t.run, daemon=True); t.thread.start(); t.up.wait(5)
    def add(t): t.shown = bool(s.Shell_NotifyIconW(0, C.byref(t.data)))
    def run(t):
        again = u.RegisterWindowMessageW('TaskbarCreated')  # Explorer was restarted
        def proc(h, m, w, l):
            if m == CLICK:
                if l in (0x202, 0x205): t.clicked()
                return 0
            if m == again: t.add(); return 0
            if m == 0x10: s.Shell_NotifyIconW(2, C.byref(t.data)); u.DestroyWindow(h); return 0
            if m == 2: u.PostQuitMessage(0); return 0
            return u.DefWindowProcW(h, m, w, l)
        t.proc = PROC(proc); me = k.GetModuleHandleW(None); wc = WC(proc=t.proc, inst=me, name=f'ClaudeTray{os.getpid()}'); u.RegisterClassW(C.byref(wc)); t.hwnd = u.CreateWindowExW(0, wc.name, 'Claude tray', 0, 0, 0, 0, 0, None, None, me, None)
        t.data = NI(size=C.sizeof(NI), hwnd=t.hwnd, id=1, flags=7, msg=CLICK, icon=picture(), tip=t.text); t.add(); t.up.set(); e = W.MSG()
        while u.GetMessageW(C.byref(e), None, 0, 0) > 0: u.DispatchMessageW(C.byref(e))
    def close(t):
        if t.hwnd: u.PostMessageW(t.hwnd, 0x10, 0, 0); t.thread.join(2)
