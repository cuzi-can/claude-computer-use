"""A small computer use for Windows. Every command works on one app, and Windows asks the person before the first use of it.

  desk.py windows                       open windows
  desk.py shot  <app> [file.png]        picture of that window only
  desk.py click <app> <x> <y> [right|double|middle]   x y as in the picture
  desk.py hover <app> <x> <y>           for tips and menus that open by themselves
  desk.py drag  <app> <x> <y> <x2> <y2> [ctrl|shift|alt] [--to <app2>]   x2 y2 as in the picture of app2. Files between folder windows and the desktop go without the mouse, into other apps --to uses the real one
  desk.py type  <app> <text>            never presses Enter
  desk.py key   <app> <enter|ctrl+shift+s|w+d|...> [seconds]   several keys together, or held, use the real keyboard
  desk.py scroll <app> <x> <y> <lines>  negative: down
  desk.py forget                        takes all permissions back, the lasting ones too
  desk.py always                        shows which apps never ask

Clicks and keys go to the window in the background: the mouse and the keyboard of the person stay free, and the orange cursor shows where Claude is.
--front  uses the real mouse and keyboard, for apps that ignore the background and for combinations like ctrl+s
--hidden without the orange cursor

<app> is the name of the program (discord), or program:part of the title (discord:general). With a title, nothing is pressed if it does not fit any more.
Push the mouse into the top left corner of the screen to stop everything."""
import sys, os, re, json, time, ctypes as C
from ctypes import wintypes as W
from PIL import Image
u, g, k = C.WinDLL('user32', use_last_error=True), C.WinDLL('gdi32'), C.WinDLL('kernel32')
C.WinDLL('shcore').SetProcessDpiAwareness(2)
HERE = os.path.dirname(os.path.abspath(__file__)); ALLOWED, LOG = os.path.join(HERE, 'allowed.json'), os.path.join(HERE, 'log.txt')
MINUTES, ASK_SECONDS = 30, 60
# a shell can do anything, and passwords are nobody's business
NEVER = {'powershell', 'pwsh', 'cmd', 'windowsterminal', 'conhost', 'wt', 'regedit', 'taskmgr', 'mmc', 'consent', 'credentialuibroker', 'keepass', 'keepassxc', '1password', 'bitwarden', 'lastpass', 'dashlane'}
for f, r, a in ((u.GetForegroundWindow, W.HWND, []), (u.GetWindowDC, W.HDC, [W.HWND]), (u.ReleaseDC, C.c_int, [W.HWND, W.HDC]), (u.PrintWindow, W.BOOL, [W.HWND, W.HDC, W.UINT]), (u.SetForegroundWindow, W.BOOL, [W.HWND]), (u.ShowWindow, W.BOOL, [W.HWND, C.c_int]), (u.IsIconic, W.BOOL, [W.HWND]), (u.IsWindowVisible, W.BOOL, [W.HWND]), (u.GetWindowRect, W.BOOL, [W.HWND, C.POINTER(W.RECT)]), (u.GetWindowTextW, C.c_int, [W.HWND, W.LPWSTR, C.c_int]), (u.GetWindowThreadProcessId, W.DWORD, [W.HWND, C.POINTER(W.DWORD)]), (u.WindowFromPoint, W.HWND, [W.POINT]), (u.GetAncestor, W.HWND, [W.HWND, W.UINT]), (u.MessageBoxTimeoutW, C.c_int, [W.HWND, W.LPCWSTR, W.LPCWSTR, W.UINT, W.WORD, W.DWORD]),
                (g.CreateCompatibleDC, W.HDC, [W.HDC]), (g.CreateCompatibleBitmap, W.HBITMAP, [W.HDC, C.c_int, C.c_int]), (g.SelectObject, W.HGDIOBJ, [W.HDC, W.HGDIOBJ]), (g.DeleteObject, W.BOOL, [W.HGDIOBJ]), (g.DeleteDC, W.BOOL, [W.HDC]), (g.GetDIBits, C.c_int, [W.HDC, W.HBITMAP, W.UINT, W.UINT, C.c_void_p, C.c_void_p, W.UINT]),
                (k.OpenProcess, W.HANDLE, [W.DWORD, W.BOOL, W.DWORD]), (k.CloseHandle, W.BOOL, [W.HANDLE]), (k.QueryFullProcessImageNameW, W.BOOL, [W.HANDLE, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD)])): f.restype, f.argtypes = r, a
class Stop(Exception): pass

# ---------------------------------------------------------------- windows
def title(h): b = C.create_unicode_buffer(512); u.GetWindowTextW(h, b, 512); return b.value
def path(h):
    p = W.DWORD(); u.GetWindowThreadProcessId(h, C.byref(p)); q = k.OpenProcess(0x1000, False, p.value)
    if not q: return ''
    b, n = C.create_unicode_buffer(1024), W.DWORD(1024); ok = k.QueryFullProcessImageNameW(q, 0, b, C.byref(n)); k.CloseHandle(q); return b.value if ok else ''
def program(h): return os.path.splitext(os.path.basename(path(h)))[0].lower()
def windows():
    out = []
    @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def each(h, _):
        if u.IsWindowVisible(h) and title(h): out.append((h, program(h), title(h)))
        return True
    u.EnumWindows(each, 0); return out
def find(app):
    name, _, part = app.lower().partition(':'); w = [x for x in windows() if x[1] == name and part in x[2].lower()]
    if not w: raise Stop(f'no open window for {app}')
    if len({x[0] for x in w}) > 1: raise Stop('more than one window, say which one with program:title -> ' + ' | '.join(x[2] for x in w))
    return w[0][0]

# ---------------------------------------------------------------- permission
def allowed():
    try: return {a: t for a, t in json.load(open(ALLOWED)).items() if t > time.time()}
    except (OSError, ValueError): return {}
ALWAYS = os.path.join(HERE, 'always.json')
def always():
    try: return json.load(open(ALWAYS))
    except (OSError, ValueError): return []
def place(p): return re.sub(r'\\app-[\d.]+\\', r'\\app-*\\', p.lower())  # Discord moves to a new folder with every update
def permit(h):
    a = program(h)
    if not a or a in NEVER: raise Stop(f'{a or "this program"} is never allowed')
    key = path(h).lower()
    if place(key) in always() or key in allowed(): return
    text = f'Claude wants to see and control this app:\n\n{a}\n{path(h)}\n\nIt can take pictures of its windows, click and type in them.\nMouse into the top left corner stops it.\n\nYes = always, never ask again for this app\nNo = only for {MINUTES} minutes\nCancel = not allowed'
    # Yes/No/Cancel, Cancel is the default, on top of everything. No answer means not allowed.
    say = u.MessageBoxTimeoutW(None, text, 'Claude: computer use', 0x3 | 0x20 | 0x200 | 0x40000 | 0x10000, 0, ASK_SECONDS * 1000)
    if say == 6: json.dump(sorted({*always(), place(key)}), open(ALWAYS, 'w'), indent=1); return
    if say != 7: raise Stop('the person did not allow it')
    json.dump({**allowed(), key: time.time() + MINUTES * 60}, open(ALLOWED, 'w'))

# ---------------------------------------------------------------- hands
for f, r, a in ((u.PostMessageW, W.BOOL, [W.HWND, W.UINT, W.WPARAM, W.LPARAM]), (u.ChildWindowFromPointEx, W.HWND, [W.HWND, W.POINT, W.UINT]), (u.ScreenToClient, W.BOOL, [W.HWND, C.POINTER(W.POINT)]), (u.IsWindow, W.BOOL, [W.HWND]), (u.IsChild, W.BOOL, [W.HWND, W.HWND]), (u.MapVirtualKeyW, W.UINT, [W.UINT, W.UINT])): f.restype, f.argtypes = r, a
class GT(C.Structure): _fields_ = [('size', W.DWORD), ('flags', W.DWORD), ('active', W.HWND), ('focus', W.HWND), ('capture', W.HWND), ('menu', W.HWND), ('move', W.HWND), ('caret', W.HWND), ('rc', W.RECT)]
class MI(C.Structure): _fields_ = [('dx', W.LONG), ('dy', W.LONG), ('data', W.DWORD), ('flags', W.DWORD), ('time', W.DWORD), ('extra', C.c_size_t)]
class KI(C.Structure): _fields_ = [('vk', W.WORD), ('scan', W.WORD), ('flags', W.DWORD), ('time', W.DWORD), ('extra', C.c_size_t)]
class IU(C.Union): _fields_ = [('mi', MI), ('ki', KI)]
class IN(C.Structure): _anonymous_ = ('u',); _fields_ = [('type', W.DWORD), ('u', IU)]
class LI(C.Structure): _fields_ = [('size', W.UINT), ('time', W.DWORD)]
mine = 0
def own():
    global mine; mine = k.GetTickCount()
def ours(i): return bool(mine) and -100 < i.time - mine <= 16  # the last input came from here, not from the person
def send(*a):
    b = (IN * len(a))(*a)
    if u.SendInput(len(a), b, C.sizeof(IN)) != len(a): raise Stop('Windows refused the input')
    own()
def press(vk=0, scan=0, up=False): return IN(1, IU(ki=KI(vk, scan, (4 if scan else 0) | (2 if up else 0), 0, 0)))
def mouse(flags, data=0): return IN(0, IU(mi=MI(0, 0, data & 0xFFFFFFFF, flags, 0, 0)))
KEYS = dict(enter=13, tab=9, esc=27, escape=27, space=32, backspace=8, delete=46, home=36, end=35, pageup=33, pagedown=34, left=37, up=38, right=39, down=40, ctrl=17, shift=16, alt=18, win=91, menu=93, capslock=20, insert=45, plus=0xBB, minus=0xBD, comma=0xBC, period=0xBE, numplus=0x6B, numminus=0x6D, nummultiply=0x6A, numdivide=0x6F, mute=0xAD, volumedown=0xAE, volumeup=0xAF, nexttrack=0xB0, previoustrack=0xB1, playpause=0xB3, **{f'num{i}': 0x60+i for i in range(10)}, **{f'f{i}': 111+i for i in range(1, 25)})
FAR = {33, 34, 35, 36, 37, 38, 39, 40, 45, 46, 91, 93, 0x6F, *range(0xAD, 0xB4)}  # keys with the extended mark
WINDOWS = {37, 38, 39, 40, 36, ord('D'), ord('M'), ord('E')}
def corner():
    p = W.POINT(); u.GetCursorPos(C.byref(p))
    if p.x <= 2 and p.y <= 2: raise Stop('stopped: the mouse is in the top left corner')
def quiet(seconds=.8, wait=15):  # never in between somebody else's typing
    end = time.time() + wait
    while time.time() < end:
        corner(); i = LI(C.sizeof(LI), 0); u.GetLastInputInfo(C.byref(i))
        if ((k.GetTickCount() - i.time) & 0xFFFFFFFF) > seconds * 1000 or ours(i): return
        time.sleep(.1)
    raise Stop('the person is using the computer, nothing done')
def still(h, app):
    corner(); part = app.lower().partition(':')[2]
    if u.GetForegroundWindow() != h: raise Stop('another window came to the front, stopped')
    if part not in title(h).lower(): raise Stop('the title of the window has changed, stopped')
def front(h, app):
    quiet()
    if u.IsIconic(h): u.ShowWindow(h, 9); time.sleep(.4)
    if u.GetForegroundWindow() != h:
        u.SetForegroundWindow(h); time.sleep(.2)
        if u.GetForegroundWindow() != h: send(press(18), press(18, up=True)); u.SetForegroundWindow(h); time.sleep(.3)  # Windows wants a key press before it lets go
    still(h, app)
def rect(h): r = W.RECT(); u.GetWindowRect(h, C.byref(r)); return r
def point(h, x, y):
    r = rect(h)
    if not (0 <= x < r.right - r.left and 0 <= y < r.bottom - r.top): raise Stop('outside of the window')
    q = W.POINT(r.left + x, r.top + y)
    if u.GetAncestor(u.WindowFromPoint(q), 2) != h: raise Stop('something else is on top at that place, nothing clicked')
    u.SetCursorPos(q.x, q.y); time.sleep(.08)

# ---------------------------------------------------------------- the second pair of hands
STATE = os.path.join(HERE, 'state.json')
def state(**k):
    try: d = json.load(open(STATE))
    except (OSError, ValueError): d = {}
    if k: d.update(k); json.dump(d, open(STATE, 'w'))
    return d
def apart(h, app):  # two people in one window would get into each other's way
    corner(); part = app.lower().partition(':')[2]
    if part not in title(h).lower(): raise Stop('the title of the window has changed, stopped')
    if u.IsIconic(h): raise Stop('the window is minimized, it has to be open (others may cover it)')
    if u.GetForegroundWindow() == h:
        i = LI(C.sizeof(LI), 0); u.GetLastInputInfo(C.byref(i))
        if ((k.GetTickCount() - i.time) & 0xFFFFFFFF) < 2000 and not ours(i): raise Stop('the person is using this window right now, stopped')
def post(h, m, w, l):
    if not u.PostMessageW(h, m, w, l & 0xFFFFFFFF): raise Stop('the window does not take messages')
def deep(h, x, y):  # the control at this place, and the place inside of it
    r = rect(h)
    if not (0 <= x < r.right - r.left and 0 <= y < r.bottom - r.top): raise Stop('outside of the window')
    c = h
    while True:
        p = W.POINT(r.left + x, r.top + y); u.ScreenToClient(c, C.byref(p)); n = u.ChildWindowFromPointEx(c, p, 7)
        if not n or n == c: return c, p.x, p.y, r.left + x, r.top + y
        c = n
def ghost(x, y, show, look='hand'):
    old = state(); state(x=x, y=y)
    if show: import subprocess; subprocess.Popen([sys.executable.replace('python.exe', 'pythonw.exe'), os.path.join(HERE, 'cursor.py'), *map(str, (old.get('x', x - 160), old.get('y', y + 120), x, y, look))], creationflags=0x8, close_fds=True); time.sleep(.45)
def polite(h, was):  # some apps push themselves to the front when they are clicked. True: it had to be undone
    end = time.time() + .35
    while time.time() < end:
        if was and was != h and u.GetForegroundWindow() == h:
            p = W.DWORD(); t, me = u.GetWindowThreadProcessId(h, C.byref(p)), k.GetCurrentThreadId(); u.AttachThreadInput(me, t, True); u.SetForegroundWindow(was); u.AttachThreadInput(me, t, False); return True
        time.sleep(.01)
    return False
def back_click(h, app, x, y, how, show):
    apart(h, app); c, a, b, sx, sy = deep(h, x, y); ghost(sx, sy, show); apart(h, app); l = b << 16 | a & 0xFFFF; dn, up, bt = {'right': (0x204, 0x205, 2), 'middle': (0x207, 0x208, 16)}.get(how, (0x201, 0x202, 1))
    if how == 'left' and 'BUTTON' in program_class(c).upper(): post(c, 0xF5, 0, 0); state(window=h, control=c); return  # classic buttons have a message of their own
    post(c, 0x200, 0, l); time.sleep(.04); post(c, dn, bt, l); time.sleep(.04); post(c, up, 0, l)
    if how == 'double': post(c, 0x203, bt, l); time.sleep(.03); post(c, up, 0, l)
    state(window=h, control=c)
def back_hover(h, app, x, y, show): apart(h, app); c, a, b, sx, sy = deep(h, x, y); ghost(sx, sy, show, 'arrow'); post(c, 0x200, 0, b << 16 | a & 0xFFFF)
def back_drag(h, app, x, y, x2, y2, show):  # sliders, selections, drawing. Files and tabs want the real mouse
    apart(h, app); c, a, b, sx, sy = deep(h, x, y); deep(h, x2, y2); ghost(sx, sy, show); l = lambda q: (round(b + (y2 - y) * q) & 0xFFFF) << 16 | round(a + (x2 - x) * q) & 0xFFFF
    post(c, 0x200, 0, l(0)); time.sleep(.04); post(c, 0x201, 1, l(0)); q = 0
    try:
        ghost(sx + x2 - x, sy + y2 - y, show)
        for i in range(1, 21): apart(h, app); post(c, 0x200, 1, l(i / 20)); q = i / 20; time.sleep(.015)
    finally: u.PostMessageW(c, 0x202, 0, l(q))
    state(window=h, control=c)
def keyboard(h):  # where the window itself would send the keys
    p = W.DWORD(); t = u.GetWindowThreadProcessId(h, C.byref(p)); g_ = GT(); g_.size = C.sizeof(GT)
    if u.GetGUIThreadInfo(t, C.byref(g_)) and g_.focus and (g_.focus == h or u.IsChild(h, g_.focus)): return g_.focus
    d = state(); c = d.get('control'); return h if program_class(h).startswith('Chrome_') else c if d.get('window') == h and c and u.IsWindow(c) else h
def program_class(h): b = C.create_unicode_buffer(256); u.GetClassNameW(W.HWND(h), b, 256); return b.value
def back_type(h, app, text):
    if any(ord(c) < 32 for c in text): raise Stop('no line breaks: Enter has to be its own command')
    for i in range(0, len(text), 8):
        apart(h, app); c = keyboard(h); e = text[i:i+8].encode('utf-16-le')
        for j in range(0, len(e), 2): post(c, 0x102, int.from_bytes(e[j:j+2], 'little'), 1); time.sleep(.004)
        time.sleep(.03)
def alone(key): key = key.lower(); return '+' not in key and (key in KEYS and key not in ('ctrl', 'shift', 'alt', 'win', 'capslock') and KEYS[key] < 0xAD or len(key) == 1 and key.isascii() and key.isalnum())
def back_key(h, app, key):
    if not alone(key): raise Stop('only single keys in the background, use --front for this one')
    apart(h, app); v = codes(key)[0]; c = keyboard(h); l = 1 | u.MapVirtualKeyW(v, 0) << 16 | (0x1000000 if v in FAR else 0); post(c, 0x100, v, l)
    time.sleep(.03); post(c, 0x101, v, l | 0xC0000000)
def back_scroll(h, app, x, y, n, show): apart(h, app); c, a, b, sx, sy = deep(h, x, y); ghost(sx, sy, show, 'arrow'); c = h if program_class(h).startswith('Chrome_') else c; post(c, 0x20A, (n * 120 & 0xFFFF) << 16, sy << 16 | sx & 0xFFFF)

def shot(h, file):
    if u.IsIconic(h): raise Stop('the window is minimized')
    r = rect(h); w, t = r.right - r.left, r.bottom - r.top; d = u.GetWindowDC(h); m = g.CreateCompatibleDC(d); b = g.CreateCompatibleBitmap(d, w, t); old = g.SelectObject(m, b); ok = u.PrintWindow(h, m, 2); g.SelectObject(m, old)
    head = (C.c_uint32 * 10)(40, w, (-t) & 0xFFFFFFFF, 1 | 32 << 16, 0, 0, 0, 0, 0, 0); buf = C.create_string_buffer(w * t * 4); g.GetDIBits(m, b, 0, t, buf, head, 0); g.DeleteObject(b); g.DeleteDC(m); u.ReleaseDC(h, d)
    if not ok: raise Stop('no picture of this window')
    Image.frombuffer('RGB', (w, t), buf, 'raw', 'BGRX', 0, 1).save(file); return f'{file} {w}x{t}'
def write(h, app, text):
    if any(ord(c) < 32 for c in text): raise Stop('no line breaks: Enter has to be its own command')
    for i in range(0, len(text), 8):
        still(h, app)
        for c in text[i:i+8]:
            e = c.encode('utf-16-le')
            for j in range(0, len(e), 2): s = int.from_bytes(e[j:j+2], 'little'); send(press(scan=s), press(scan=s, up=True))
        time.sleep(.03)
def spot(h, x, y):  # a place on the screen where this window is really the one on top
    r = rect(h)
    if not (0 <= x < r.right - r.left and 0 <= y < r.bottom - r.top): raise Stop('outside of the window')
    q = W.POINT(r.left + x, r.top + y); t = u.GetAncestor(u.WindowFromPoint(q), 2); desktop = ('Progman', 'WorkerW')
    if t != h and not (program_class(h) in desktop and program_class(t) in desktop): raise Stop(f'something else is on top at {x} {y} of {program(h)}, nothing dragged. Move the windows apart first, by dragging a title bar')
    return q
def carry(h, app, x, y, h2, app2, x2, y2, hold, show):  # files from folder to folder, only the orange cursor moves. None: there is no file at this place
    import subprocess
    apart(h, app); apart(h2, app2); r, r2 = rect(h), rect(h2); a, b = (r.left + x, r.top + y), (r2.left + x2, r2.top + y2)
    for q, w, z in ((r, x, y), (r2, x2, y2)):
        if not (0 <= w < q.right - q.left and 0 <= z < q.bottom - q.top): raise Stop('outside of the window')
    ghost(*a, show); corner()
    o = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', os.path.join(HERE, 'carry.ps1'), *map(str, (h, *a, h2, *b)), *([hold] if hold else [])], stdin=subprocess.DEVNULL, capture_output=True, creationflags=0x08000000).stdout.decode('utf-8', 'replace').strip()
    if o == 'NOITEM': return None
    if not o.startswith('OK '): raise Stop(o.removeprefix('STOP ') or 'the file could not be moved')
    ghost(*b, show); return o[3:]
def carried():  # Windows shows a picture of what is being dragged
    found = []
    @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def each(w, _):
        if u.IsWindowVisible(w) and program_class(w) == 'SysDragImage': found.append(w)
        return True
    u.EnumWindows(each, 0); return bool(found)
def drag(h, app, x, y, h2, app2, x2, y2, hold):
    if hold and hold not in ('ctrl', 'shift', 'alt'): raise Stop('only ctrl, shift or alt can be held')
    if h2 != h: front(h2, app2)  # so that it is right behind the first one
    front(h, app); a, b = spot(h, x, y), spot(h2, x2, y2); at = W.POINT()
    def go(px, py): u.SetCursorPos(px, py); send(mouse(1))
    go(a.x, a.y); time.sleep(.12); still(h, app); send(mouse(2)); ok = False
    try:
        time.sleep(.15); n = max(15, min(60, int(((b.x - a.x) ** 2 + (b.y - a.y) ** 2) ** .5 / 20))); want = (a.x, a.y)
        sx, sy = ((b.x > a.x) - (b.x < a.x)) * 3, ((b.y > a.y) - (b.y < a.y)) * 3
        for _ in range(4): want = (want[0] + sx, want[1] + sy); go(*want); time.sleep(.04)  # slowly at first, or a busy app misses the start
        a = W.POINT(*want)
        if h2 != h and program(h) == 'explorer':
            end = time.time() + 1.5
            while not carried():
                corner()
                if time.time() > end: raise Stop('the file was not picked up, nothing was dropped. Take a new picture, click only this file with front, then drag it again')
                time.sleep(.03)
        for i in range(1, n + 1):
            corner(); u.GetCursorPos(C.byref(at))
            if abs(at.x - want[0]) > 3 or abs(at.y - want[1]) > 3: raise Stop('the person moved the mouse, the drag was cancelled')
            want = (round(a.x + (b.x - a.x) * i / n), round(a.y + (b.y - a.y) * i / n)); go(*want); time.sleep(.015)
        if hold: send(press(KEYS[hold]))  # only here: earlier, Explorer selects files instead of picking one up
        for _ in range(5):  # the target needs a moment to notice
            time.sleep(.08); corner(); u.GetCursorPos(C.byref(at))
            if abs(at.x - b.x) > 3 or abs(at.y - b.y) > 3: raise Stop('the person moved the mouse, the drag was cancelled')
            go(b.x, b.y)
        ok = True
    finally:  # never leave a button or key down. Esc first: then nothing is dropped
        if not ok: send(press(27), press(27, up=True)); time.sleep(.1)
        send(mouse(4)); time.sleep(.1)
        if hold: send(press(KEYS[hold], up=True))
def codes(keys):  # ctrl+shift+s, w+d, ctrl+plus: any number of keys
    v = []
    for n in keys.lower().split('+'):
        if n in KEYS: v.append(KEYS[n])
        elif len(n) == 1 and n.isascii() and n.isalnum(): v.append(ord(n.upper()))
        elif len(n) == 1 and (c := u.VkKeyScanW(ord(n))) not in (-1, 0xFFFF): v += [16] * bool(c & 0x100) + [c & 0xFF]  # where this sign is on the keyboard of the person
        else: raise Stop(f'unknown key {n or "+ (it is called plus)"}')
    v = list(dict.fromkeys(v))
    if 91 in v and (len(v) < 2 or not set(v) <= {91, 16, *WINDOWS}): raise Stop('with the Windows key only the arrows, home, d, m and e')  # not the start menu or Run: they start programs
    return v
def tap(vk, up=False): return IN(1, IU(ki=KI(vk, u.MapVirtualKeyW(vk, 0), (1 if vk in FAR else 0) | (2 if up else 0), 0, 0)))  # with the place on the keyboard, games look at that
def combo(h, app, keys, seconds=0.):
    if not 0 <= seconds <= 10: raise Stop('keys can be held for 10 seconds at most')
    v, down = codes(keys), []; still(h, app)
    try:
        for x in v: down.append(x); send(tap(x)); time.sleep(.015)
        end, again = time.time() + max(seconds, .04), time.time() + .5
        while time.time() < end:
            if seconds: still(h, app)
            if time.time() >= again and v[-1] not in (16, 17, 18, 91): send(tap(v[-1])); again = time.time() + .035  # a held key repeats
            time.sleep(.01)
    finally:  # never leave a key down
        for x in reversed(down): u.SendInput(1, C.byref(tap(x, True)), C.sizeof(IN))
        own()

def run(a):
    real, show = '--front' in a, '--hidden' not in a; a = [x for x in a if x not in ('--front', '--hidden')]
    if not a or a[0] in ('-h', '--help', 'help'): return __doc__
    c, a = a[0], a[1:]; to = None
    if c == 'drag' and '--to' in a: i = a.index('--to'); to = a[i+1]; del a[i:i+2]
    if c == 'windows': return '\n'.join(f'{p}: {t}' for _, p, t in windows() if p not in NEVER)
    if c == 'always': return '\n'.join(always()) or 'none'
    if c == 'forget': json.dump({}, open(ALLOWED, 'w')); json.dump([], open(ALWAYS, 'w')); return 'all permissions taken back'
    if c not in ('shot', 'click', 'hover', 'drag', 'type', 'key', 'scroll') or not a: return __doc__
    app, a = a[0], a[1:]; h = find(app); permit(h); out = 'done'
    if to: h2 = find(to); permit(h2)
    if c == 'drag': x, y, x2, y2 = map(int, a[:4]); hold = a[4] if len(a) > 4 else ''
    if c == 'key' and (len(a) > 1 or not alone(a[0])): real = True
    moved = None
    if c == 'drag' and not real:
        if program(h) == 'explorer' and (not to or program(h2) == 'explorer'):
            moved = carry(h, app, x, y, h2 if to else h, to or app, x2, y2, hold, show)
            if not moved and to: raise Stop('there is no file at this place, nothing was moved')
        real = not moved and bool(to or hold)
    if c == 'shot': out = shot(h, a[0] if a else os.path.join(HERE, 'shot.png'))
    elif moved: out = moved
    elif not real:
        was = u.GetForegroundWindow()
        if c == 'click': back_click(h, app, int(a[0]), int(a[1]), a[2] if len(a) > 2 else 'left', show)
        elif c == 'hover': back_hover(h, app, int(a[0]), int(a[1]), show)
        elif c == 'drag': back_drag(h, app, x, y, x2, y2, show)
        elif c == 'type': back_type(h, app, a[0])
        elif c == 'key': back_key(h, app, a[0])
        else: back_scroll(h, app, int(a[0]), int(a[1]), int(a[2]), show)
        if polite(h, was): out = 'done, but the app came to the front for a moment. ' + ('The window of the person is back.' if u.GetForegroundWindow() == was else 'The window of the person is NOT back, tell them.')
    elif c == 'drag': drag(h, app, x, y, h2 if to else h, to or app, x2, y2, hold)
    else:
        if c == 'click': x, y, how = int(a[0]), int(a[1]), a[2] if len(a) > 2 else 'left'
        front(h, app)
        if c == 'click':
            point(h, x, y); still(h, app); dn, up = {'right': (8, 16), 'middle': (32, 64)}.get(how, (2, 4))
            for _ in range(2 if how == 'double' else 1): send(mouse(dn), mouse(up)); time.sleep(.06)
        elif c == 'hover': point(h, int(a[0]), int(a[1])); send(mouse(1))
        elif c == 'type': write(h, app, a[0])
        elif c == 'key': combo(h, app, a[0], float(a[1]) if len(a) > 1 else 0.)
        else: point(h, int(a[0]), int(a[1])); still(h, app); send(mouse(0x800, int(a[2]) * 120))
    with open(LOG, 'a', encoding='utf-8') as f: f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {c} {app} {len(a[0]) if c == 'type' else ' '.join(a)}{' characters' if c == 'type' else ''}{' to ' + to if to else ''}\n")
    return out
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    try: print(run(sys.argv[1:]))
    except Stop as e: print('STOPPED:', e); sys.exit(1)
    except (IndexError, ValueError): print(__doc__); sys.exit(2)
