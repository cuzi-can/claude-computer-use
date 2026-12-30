"""The orange cursor: cursor.py <from x> <from y> <to x> <to y> [arrow|hand]. Only a picture: clicks go through it, and Windows never gives it the focus."""
import sys, time, ctypes as C
from ctypes import wintypes as W
from PIL import Image
C.WinDLL('shcore').SetProcessDpiAwareness(2); u, g, k = C.WinDLL('user32'), C.WinDLL('gdi32'), C.WinDLL('kernel32')
for f, r, a in ((u.CreateWindowExW, W.HWND, [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, C.c_int, C.c_int, C.c_int, C.c_int, W.HWND, W.HMENU, W.HINSTANCE, C.c_void_p]), (u.GetDC, W.HDC, [W.HWND]), (g.CreateCompatibleDC, W.HDC, [W.HDC]), (g.CreateDIBSection, W.HBITMAP, [W.HDC, C.c_void_p, W.UINT, C.POINTER(C.c_void_p), W.HANDLE, W.DWORD]), (g.SelectObject, W.HGDIOBJ, [W.HDC, W.HGDIOBJ]), (u.UpdateLayeredWindow, W.BOOL, [W.HWND, W.HDC, C.c_void_p, C.c_void_p, W.HDC, C.c_void_p, W.DWORD, C.c_void_p, W.DWORD]), (u.ShowWindow, W.BOOL, [W.HWND, C.c_int]), (u.DestroyWindow, W.BOOL, [W.HWND])): f.restype, f.argtypes = r, a
import os, json
HERE = os.path.dirname(os.path.abspath(__file__)); SPOT = json.load(open(HERE + '/spots.json')); x0, y0, x1, y1 = map(int, sys.argv[1:5]); last = sys.argv[5] if len(sys.argv) > 5 else 'hand'
def load(name):  # blue green red, multiplied with alpha, as Windows wants it
    im = Image.open(f'{HERE}/{name}.png').convert('RGBA').convert('RGBa'); r, gr, b, a = im.split(); return im.size, Image.merge('RGBA', (b, gr, r, a)).tobytes(), SPOT[name]
pics = {n: load(n) for n in {'arrow', last}}; sc = u.GetDC(None); mem = {}
for n, ((w, h), raw, spot) in pics.items(): m = g.CreateCompatibleDC(sc); bits = C.c_void_p(); head = (C.c_uint32 * 10)(40, w, (-h) & 0xFFFFFFFF, 1 | 32 << 16); bmp = g.CreateDIBSection(sc, head, 0, C.byref(bits), None, 0); C.memmove(bits, raw, len(raw)); g.SelectObject(m, bmp); mem[n] = m
# layered, see-through for clicks, never active, not in the task bar, on top
win = u.CreateWindowExW(0x80000 | 0x20 | 0x08000000 | 0x80 | 0x8, 'Static', 'Claude cursor', 0x80000000, x0, y0, 8, 8, None, None, None, None); zero, t0, seen = W.POINT(0, 0), time.time(), False
while (t := time.time() - t0) < 2:
    q = min(1, t / .35); now = last if q >= 1 else 'arrow'; m = mem[now]; size = W.SIZE(*pics[now][0]); sx, sy = pics[now][2]; q = q * q * (3 - 2 * q); p = W.POINT(round(x0 + (x1 - x0) * q) - sx, round(y0 + (y1 - y0) * q) - sy); al = 255 if t < 1.6 else int(255 * (2 - t) / .4); u.UpdateLayeredWindow(win, sc, C.byref(p), C.byref(size), m, C.byref(zero), 0, C.byref(C.c_uint32(al << 16 | 1 << 24)), 2)
    if not seen: u.ShowWindow(win, 4); seen = True
    e = W.MSG()
    while u.PeekMessageW(C.byref(e), None, 0, 0, 1): u.DispatchMessageW(C.byref(e))
    time.sleep(.012)
u.DestroyWindow(win)
