"""Hold the right Ctrl key for two seconds, speak, let go: what was said is typed into the Claude Code chat and sent.
If no chat is open, Claude does it invisibly by itself (alone.py) and the panel shows the answer. Pressing the right Ctrl key again stops it, the mouse in the top left corner too.

  voice.py          runs in the background (start it with pythonw)
  voice.py stop     ends it

Esc while speaking throws it away. The microphone is only open while the key is held. The speech is turned into text on this computer, no sound is saved or sent.
It only types when the box of the chat is empty and waiting. Otherwise, for example when Claude Code asks a question, nothing is typed and the text goes to the clipboard.
Settings: voice.json"""
import sys, os, json, time, threading, subprocess, ctypes as C
from ctypes import wintypes as W
import numpy as np
import alone
HERE = os.path.dirname(os.path.abspath(__file__)); CONF = dict(session='', hold=2.0, longest=120, model='small.en', words='Claude, Discord, Steam, Firefox, GitHub, Downloads', tail=f'[spoken; for apps use Computer Use: {os.path.join(HERE, "desk.py")}]')
try: CONF.update(json.load(open(os.path.join(HERE, 'voice.json'), encoding='utf-8')))
except OSError: pass
k, u = C.WinDLL('kernel32', use_last_error=True), C.WinDLL('user32'); u.GetForegroundWindow.restype = W.HWND; RCTRL, ESC, QUIT = 0xA3, 0x1B, 'ClaudeVoiceStop'
k.CreateFileW.restype = k.CreateMutexW.restype = k.CreateEventW.restype = W.HANDLE; k.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p, W.DWORD, W.DWORD, W.HANDLE]; u.GetAsyncKeyState.restype = C.c_short
class Busy(Exception): pass
class NoChat(Busy): pass

# ---------------------------------------------------------------- the chat
class CI(C.Structure): _fields_ = [(n, W.SHORT) for n in ('w', 'h', 'cx', 'cy')]+[('attr', W.WORD)]+[(n, W.SHORT) for n in ('l', 't', 'r', 'b', 'mw', 'mh')]
class KE(C.Structure): _fields_ = [('down', W.BOOL), ('count', W.WORD), ('vk', W.WORD), ('scan', W.WORD), ('char', W.WCHAR), ('state', W.DWORD)]
class IR(C.Structure): _fields_ = [('type', W.WORD), ('key', KE)]
class Chat:  # joins the console of Claude Code for a moment. The window does not have to be in front.
    def __init__(s, pid): s.pid = pid
    def __enter__(s):
        k.FreeConsole()
        if not k.AttachConsole(s.pid): raise NoChat('The chat was not found.')
        s.out, s.inp = (W.HANDLE(k.CreateFileW(n, 0xC0000000, 3, None, 3, 0, None)) for n in ('CONOUT$', 'CONIN$')); return s
    def __exit__(s, *a): k.CloseHandle(s.out); k.CloseHandle(s.inp); k.FreeConsole()
    def rows(s):
        i, n = CI(), W.DWORD(); k.GetConsoleScreenBufferInfo(s.out, C.byref(i)); r = {}
        for y in range(i.t, i.b + 1): b = C.create_unicode_buffer(i.w + 1); k.ReadConsoleOutputCharacterW(s.out, b, i.w, W.DWORD(y << 16), C.byref(n)); r[y] = b.value.rstrip()
        return i, r
    def ready(s):  # an empty box: a line, the arrow with the cursor right behind it, a line
        i, r = s.rows(); line = lambda y: r.get(y, '').lstrip().startswith('─' * 10); return r.get(i.cy, '').startswith('❯') and i.cx == 2 and line(i.cy - 1) and line(i.cy + 1)
    def keys(s, text, vk=0):
        for c in text: a = (IR * 2)(IR(1, KE(True, 1, vk, 0, c, 0)), IR(1, KE(False, 1, vk, 0, c, 0))); n = W.DWORD(); k.WriteConsoleInputW(s.inp, a, 2, C.byref(n)); time.sleep(.002)
def find():
    q = "Get-CimInstance Win32_Process -Filter \"Name='claude.exe'\" | ForEach-Object { \"$($_.ProcessId) $($_.CommandLine -replace '\s+', ' ')\" }"; o = subprocess.run(['powershell', '-NoProfile', '-Command', q], stdin=subprocess.DEVNULL, capture_output=True, text=True, creationflags=0x08000000).stdout.split('\n'); p = [x.split(' ', 1) for x in o if len(x.split()) > 1 and '--ant-search-server' not in x and '--strict-mcp-config' not in x]; mine = [x for x in p if CONF['session'] and CONF['session'] in x[1]] or (p if len(p) == 1 else [])
    if len(mine) != 1: raise NoChat('This chat is not open.' if not p else 'More than one chat is open, and none of them is the right one.')
    return int(mine[0][0])
def say(pid, text, enter=True):
    text = ' '.join(''.join(c if c.isprintable() else ' ' for c in text).split())
    if text[:1] in '!/#@&': text = 'Voice: ' + text  # never a command
    with Chat(pid) as c:
        if not c.ready(): raise Busy('The chat is waiting for something else.')
        c.keys(text + ' ' + CONF['tail']); time.sleep(.6); i, r = c.rows()
        if ''.join(CONF['tail'][-14:].split()) not in ''.join(''.join(r.values()).split()): raise Busy('The text did not arrive in the chat.')
        if enter: c.keys('\r', 13)

# ---------------------------------------------------------------- the ears
model, used, lock = None, 0, threading.Lock()
def load():
    global model, used
    with lock:
        used = time.time()
        if model is None: os.environ['HF_HUB_DISABLE_SYMLINKS_WARNING'] = '1'; from faster_whisper import WhisperModel; model = WhisperModel(CONF['model'], device='cpu', compute_type='int8', cpu_threads=max(4, os.cpu_count() // 2))
    return model
def hear(a, rate):
    if len(a) < rate * .4 or np.abs(a).max() < .01: return ''
    a = np.interp(np.arange(0, len(a), rate / 16000), np.arange(len(a)), a).astype(np.float32); s, _ = load().transcribe(a, language='en', beam_size=3, vad_filter=True, initial_prompt=CONF['words'], condition_on_previous_text=False); return ' '.join(x.text.strip() for x in s if x.no_speech_prob < .7).strip()
class Mic:
    def __init__(s): import pyaudio; s.p = pyaudio.PyAudio(); d = s.p.get_default_input_device_info(); s.rate = int(d['defaultSampleRate']); s.name, s.data, s.loud = d['name'], [], 0.; s.st = s.p.open(format=pyaudio.paInt16, channels=1, rate=s.rate, input=True, frames_per_buffer=1024, stream_callback=s.more)
    def more(s, b, *_): a = np.frombuffer(b, np.int16) / 32768; s.data.append(a); s.loud = float(np.sqrt((a * a).mean())); return None, 0
    def stop(s): s.st.stop_stream(); s.st.close(); s.p.terminate(); return np.concatenate(s.data) if s.data else np.zeros(0)

# ---------------------------------------------------------------- the panel
def main():
    global model
    import tkinter as tk; C.WinDLL('shcore').SetProcessDpiAwareness(2); k.CreateMutexW(None, False, 'ClaudeVoice')
    if C.get_last_error() == 183: return
    stop = W.HANDLE(k.CreateEventW(None, True, False, QUIT)); front = W.HWND(u.GetForegroundWindow()); r = tk.Tk(); r.withdraw(); r.overrideredirect(True); r.attributes('-topmost', True); r.configure(bg='#e8722a'); X, Y = 560, 118
    f = tk.Frame(r, bg='#15161d'); f.place(x=2, y=2, width=X-4, height=Y-4); head = tk.Label(f, bg='#15161d', fg='#e8722a', font=('Segoe UI Semibold', 14), anchor='w'); head.place(x=18, y=10, width=X-40); body = tk.Label(f, bg='#15161d', fg='#e8e8ec', font=('Segoe UI', 11), anchor='nw', justify='left', wraplength=X-44); body.place(x=18, y=40, width=X-40, height=46); bar = tk.Frame(f, bg='#e8722a'); r.geometry(f'{X}x{Y}+{(r.winfo_screenwidth()-X)//2}+{r.winfo_screenheight()-Y-90}'); r.update_idletasks(); h = u.GetParent(r.winfo_id()) or r.winfo_id(); u.SetWindowLongW(h, -20, u.GetWindowLongW(h, -20) | 0x08000000 | 0x80 | 0x8)
    def back(w):  # the panel is only looked at, whatever was in front stays there
        if w.value and u.GetForegroundWindow() != w.value: p = W.DWORD(); u.GetWindowThreadProcessId(W.HWND(u.GetForegroundWindow()), C.byref(p)); p.value == os.getpid() and u.SetForegroundWindow(w)
    r.after(50, lambda: back(front))
    S = dict(state='idle', since=0, mic=None, hide=0, was=False, cancel=False)
    def size(w, n): f.place_configure(width=w-4, height=n-4); head.place_configure(width=w-40); body.place_configure(width=w-40, height=n-72); r.geometry(f'{w}x{n}+{(r.winfo_screenwidth()-w)//2}+{r.winfo_screenheight()-n-90}'); r.update_idletasks()
    def fit():  # as high as the text needs, and wider when it would get too high
        w = X
        while True:
            body['wraplength'] = w - 44; r.update_idletasks(); n = max(Y, body.winfo_reqheight() + 72)
            if n <= r.winfo_screenheight() * .6 or w >= r.winfo_screenwidth() - 200: return size(w, min(n, r.winfo_screenheight() - 120))
            w = min(w + 200, r.winfo_screenwidth() - 200)
    def show(a, b, hide=0, whole=False):
        w = W.HWND(u.GetForegroundWindow()); head['text'], body['text'] = a, b
        if whole: fit()
        else: body['wraplength'] = X - 44; size(X, Y)
        S['hide'] = time.time() + hide if hide else 0; u.ShowWindow(h, 4); u.SetWindowPos(h, W.HWND(-1), 0, 0, 0, 0, 0x13); back(w)
    def gone(): bar.place_forget(); u.ShowWindow(h, 0); S['hide'] = 0
    down = lambda v: u.GetAsyncKeyState(v) & 0x8000
    def work(a, rate):
        try:
            t = hear(a, rate)
            if S['cancel']: return r.after(0, lambda: finish('Stopped', 'Nothing was sent.'))
            if not t: return r.after(0, lambda: finish('Nothing heard', 'Nothing was sent.'))
            try: say(find(), t); r.after(0, lambda: finish('Sent', t))
            except NoChat:
                r.after(0, lambda: show('Working on it...  (right Ctrl stops it)', t, 4))
                try: d = alone.ask(t); r.after(0, lambda: finish('Done', d, 10))
                except alone.Failed as e: m = str(e); r.after(0, lambda: finish('Not finished', m, 10))
            except Busy as e: m = str(e); r.after(0, lambda: (r.clipboard_clear(), r.clipboard_append(t), finish('Not sent: ' + m, 'It is in the clipboard:  ' + t, 7)))
        except Exception as e: m = f'{type(e).__name__}: {e}'; r.after(0, lambda: finish('Something went wrong, nothing was sent', m[:160], 8))
    def finish(a, b, s=3.5): S['state'] = 'idle'; show(a, b, s, True)
    def tick():
        global model
        now, on = time.time(), down(RCTRL); st = S['state']
        if k.WaitForSingleObject(stop, 0) == 0: alone.cancel(); r.destroy(); return
        if alone.running() and not alone.stopped: p = W.POINT(); u.GetCursorPos(C.byref(p)); p.x <= 2 and p.y <= 2 and threading.Thread(target=alone.cancel, daemon=True).start()
        if st == 'work' and on and not S['was']: S['cancel'] = True  # pressed again, not still held
        S['was'] = on
        if S['cancel'] and st == 'work' and alone.running() and not alone.stopped: threading.Thread(target=alone.cancel, daemon=True).start()
        if st == 'idle' and on: S.update(state='wait', since=now)
        elif st == 'wait':
            if not on: S['state'] = 'idle'
            elif any(down(v) for v in range(1, 255) if v not in (0x11, RCTRL)): S['state'] = 'other'  # it is a shortcut, or a game
            elif now - S['since'] >= CONF['hold']:
                threading.Thread(target=load, daemon=True).start()
                try: S['mic'] = Mic(); S.update(state='listen', since=now); show('Listening...', 'Let go to send, Esc to cancel.\n' + S['mic'].name); bar.place(x=18, y=Y-20, width=2, height=5)
                except Exception as e: S['state'] = 'other'; show('No microphone', str(e)[:160], 6)
        elif st == 'other' and not on: S['state'] = 'idle'
        elif st == 'listen':
            bar.place_configure(width=max(2, min(X - 40, int(S['mic'].loud ** .5 * 900))))
            if down(ESC): S['mic'].stop(); bar.place_forget(); S['state'] = 'other'; show('Cancelled', 'Nothing was sent.', 1.5)
            elif not on or now - S['since'] > CONF['longest']: a, rate = S['mic'].stop(), S['mic'].rate; bar.place_forget(); S.update(state='work', cancel=False); show('Writing it down...', ''); threading.Thread(target=work, args=(a, rate), daemon=True).start()
        if S['hide'] and now > S['hide']: gone()
        if model is not None and S['state'] == 'idle' and now - used > 300: model = None  # gives the memory back
        r.after(20, tick)
    r.after(20, tick); r.mainloop()
if __name__ == '__main__':
    if sys.argv[1:] == ['stop']: e = k.OpenEventW(2, False, QUIT); print('stopped' if e and k.SetEvent(W.HANDLE(e)) else 'was not running')
    elif sys.argv[1:]: print(__doc__)
    else: main()
