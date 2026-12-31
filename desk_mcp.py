"""desk.py as an MCP server, for the Claude that alone.py starts. It can do what desk.py can, where every app is asked for as always, and run PowerShell if voice.json says "shell": true. That never asks, and every command is written to log.txt."""
import sys, os, io, json, time, base64, tempfile, subprocess
import desk
from PIL import Image
LONGEST, scale = 1400, {}  # big pictures are made smaller, the places are counted back to the real window
S, I, B = {'type': 'string'}, {'type': 'integer'}, {'type': 'boolean', 'description': 'use the real mouse and keyboard; only if the background way did nothing, or for combinations like ctrl+s'}
APP = {'type': 'string', 'description': 'program name from windows (discord), or program:part of the title (discord:general)'}
SEC = {'type': 'number', 'description': 'hold the keys down this long, 10 at most'}
P = {'type': 'boolean', 'description': 'false: no picture afterwards, for a step in between that needs no check'}
def tool(name, about, need, **props): return {'name': name, 'description': about, 'inputSchema': {'type': 'object', 'properties': props, 'required': need}}
TOOLS = [tool('windows', 'List the open windows as program: title', []),
         tool('shot', 'Picture of one window. Needed before click and scroll.', ['app'], app=APP),
         tool('click', 'Click at x y as in the last picture of this app', ['app', 'x', 'y'], app=APP, x=I, y=I, how={'type': 'string', 'enum': ['left', 'right', 'double', 'middle']}, front=B, picture=P),
         tool('hover', 'Move onto x y without clicking, for tips and menus. With front the real mouse stays there.', ['app', 'x', 'y'], app=APP, x=I, y=I, front=B, picture=P),
         tool('drag', 'Press at x y, move to to_x to_y, let go. For another window give to_app; to_x to_y are then as in the last picture of to_app, and neither may be minimized. Files between folder windows and the desktop go without front, and the answer says what was moved. Files into other apps use the real mouse, there both places must be visible. Tabs, title bars (moves a window) and window edges need front. Dropping a file moves it on the same drive and copies it to another one; hold ctrl always copies, shift always moves. All selected files go along, so click only the wanted one first and check the picture. Only drop on a folder, app or bin that the request names. ', ['app', 'x', 'y', 'to_x', 'to_y'], app=APP, x=I, y=I, to_x=I, to_y=I, to_app=APP, hold={'type': 'string', 'enum': ['ctrl', 'shift', 'alt']}, front=B, picture=P),
         tool('type', 'Type text without line breaks. Never presses Enter.', ['app', 'text'], app=APP, text=S, front=B, picture=P),
         tool('key', 'Press a key (enter, tab, f5, k) or several at the same time (ctrl+s, ctrl+shift+t, w+d). seconds holds them down, for games. Several keys and held keys use the real keyboard by themselves. A shortcut you know for sure is often quicker and safer than clicks: ctrl+l for the address bar, ctrl+f to search, tab to the next field. Also: plus, minus, comma, period, num0-num9, insert, menu, volumeup, volumedown, mute, playpause, nexttrack, previoustrack, win+arrows, win+d.', ['app', 'key'], app=APP, key=S, seconds=SEC, front=B, picture=P),
         tool('scroll', 'Scroll at x y of the last picture. Negative lines: down', ['app', 'x', 'y', 'lines'], app=APP, x=I, y=I, lines=I, front=B, picture=P),
         tool('steps', 'Several steps in one window, one after the other, with one picture at the end. Much faster: use it whenever the next steps are clear from the picture you have, like click a field, type, press tab, type. It ends at the first step that fails and says which were done. Stop before a step that depends on something you have not seen yet (a menu, a dialog, a page that loads), and before anything that sends, buys, deletes or overwrites: look at the picture first.', ['app', 'steps'], app=APP, front=B,
              steps={'type': 'array', 'minItems': 1, 'maxItems': 12, 'items': {'type': 'object', 'required': ['do'], 'properties': {'do': {'type': 'string', 'enum': ['click', 'hover', 'type', 'key', 'scroll']}, 'x': I, 'y': I, 'how': {'type': 'string', 'enum': ['left', 'right', 'double', 'middle']}, 'text': S, 'key': S, 'seconds': SEC, 'lines': I, 'front': B}}}),
         tool('shell', 'Run a PowerShell 5.1 command as the user, starting in the home folder. Opens apps too: Start-Process with a path, a link or shell:AppsFolder\\<AppID> from Get-StartApps. Stops after 2 minutes. An app needs a moment before its window is there.', ['command'], command=S)]
def shell_on():  # off unless the person turned it on
    try:
        with open(os.path.join(desk.HERE, 'voice.json'), encoding='utf-8') as f: return json.load(f).get('shell') is True
    except (OSError, ValueError, AttributeError): return False
def text(t, bad=False): return {'content': [{'type': 'text', 'text': t}], 'isError': bad}
def shot(app):
    f, file = tempfile.mkstemp('.png'); os.close(f)
    try:
        desk.run(['shot', app, file])
        with Image.open(file) as im: im = im.convert('RGB')
    finally: os.remove(file)
    s = scale[app] = max(1, max(im.size) / LONGEST); im = im.resize((round(im.width / s), round(im.height / s))); b = io.BytesIO(); im.save(b, 'JPEG', quality=88)
    return {'content': [{'type': 'image', 'data': base64.b64encode(b.getvalue()).decode(), 'mimeType': 'image/jpeg'}, {'type': 'text', 'text': f'{im.width}x{im.height}'}]}
def shell(command):
    with open(desk.LOG, 'a', encoding='utf-8') as f: f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} shell {json.dumps(command, ensure_ascii=False)}\n")
    code = "$ProgressPreference='SilentlyContinue'; [Console]::OutputEncoding=[Text.Encoding]::UTF8\n" + command
    with tempfile.TemporaryFile() as out:  # a file and not a pipe: an app that was started would keep a pipe open
        p = subprocess.Popen(['powershell', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command', code], cwd=os.path.expanduser('~'), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, creationflags=0x08000000)
        try: p.wait(120); late = ''
        except subprocess.TimeoutExpired: p.kill(); p.wait(); late = '\nSTOPPED after 2 minutes'
        out.seek(0); t = out.read().decode('utf-8', 'replace').strip()
    if len(t) > 20000: t = t[:10000] + '\n... shortened ...\n' + t[-10000:]
    return text((t or 'no output') + late, bool(late or p.returncode))
def look(done, app):
    time.sleep(.5)  # the app needs a moment to react
    try: done['content'] += [*shot(app)['content'], {'type': 'text', 'text': f'picture of {app}, half a second later'}]
    except desk.Stop as e: done['content'].append({'type': 'text', 'text': f'no picture afterwards: {e}'})
    return done
def steps(a):
    did, bad = [], ''
    for n, one in enumerate(a['steps'], 1):
        if one.get('do') not in ('click', 'hover', 'type', 'key', 'scroll'): bad = f'step {n}: not possible here'; break
        try: call(one['do'], {'front': a.get('front'), **one, 'app': a['app'], 'picture': False}); did.append(one['do'])
        except (desk.Stop, KeyError, ValueError) as e: bad = f'STOPPED at step {n} ({one["do"]}): {e if isinstance(e, desk.Stop) else "something is missing: " + str(e)}'; break
        if n < len(a['steps']): time.sleep(.7 if one['do'] == 'click' else .25)  # measured: a key .25 after a click gets lost in windows in the background
    return look(text(f'done: {", ".join(did) or "nothing"}' + (f'\n{bad}, the steps after it were not done' if bad else ''), bool(bad)), a['app'])
def call(name, a):
    if name == 'windows': return text(desk.run(['windows']))
    if name == 'shell':
        if not shell_on(): raise desk.Stop('the shell is turned off')
        return shell(a['command'])
    if name == 'steps': return steps(a)
    app = a['app']
    if name == 'shot': return shot(app)
    front = ['--front'] if a.get('front') else []
    if name in ('click', 'scroll', 'hover', 'drag'):
        to = a.get('to_app') or app
        if app not in scale or name == 'drag' and to not in scale: raise desk.Stop('take a picture of this app first, with the same app name')
        x, y = (str(int(a[n] * scale[app])) for n in 'xy')
        if name == 'drag': rest = [x, y, *(str(int(a[n] * scale[to])) for n in ('to_x', 'to_y')), *([a['hold']] if a.get('hold') else []), *(['--to', to] if to != app else [])]
        elif name == 'hover': rest = [x, y]
        else: rest = [x, y, a.get('how', 'left') if name == 'click' else str(a['lines'])]
    elif name in ('type', 'key'): rest = [a['text']] if name == 'type' else [a['key'], *([str(float(a['seconds']))] if a.get('seconds') else [])]
    else: raise desk.Stop('no such tool')
    done = text(desk.run([name, app, *rest, *front]))
    if a.get('picture') is False: return done
    return look(done, a.get('to_app') or app)
def answer(m):
    if m['method'] == 'initialize': return {'protocolVersion': m['params']['protocolVersion'], 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'desk', 'version': '1'}}
    if m['method'] == 'tools/list': return {'tools': [t for t in TOOLS if t['name'] != 'shell' or shell_on()]}
    if m['method'] == 'tools/call':
        try: return call(m['params']['name'], m['params'].get('arguments') or {})
        except desk.Stop as e: return text(f'STOPPED: {e}', True)
        except Exception as e: return text(f'{type(e).__name__}: {e}', True)
    if m['method'] == 'ping': return {}
if __name__ == '__main__':
    sys.stdin.reconfigure(encoding='utf-8'); sys.stdout.reconfigure(encoding='utf-8')
    for line in sys.stdin:
        if not line.strip(): continue
        m = json.loads(line)
        if 'id' not in m or 'method' not in m: continue
        r = answer(m); print(json.dumps({'jsonrpc': '2.0', 'id': m['id'], **({'result': r} if r is not None else {'error': {'code': -32601, 'message': 'unknown method'}})}), flush=True)
