"""Reads answers aloud with Piper (folder tts), on the graphics card if its libraries are in the folder gpu. Nothing leaves this computer.
The voice has a process of its own: loading it would hold up the panel and the keys, and its memory is free again when it ends after five minutes without work.

  speech.py <text>      a try"""
import sys, os, re, json, time, glob, threading, subprocess, ctypes
HERE = os.path.dirname(os.path.abspath(__file__)); lock, voice, used, number, busy, error = threading.Lock(), None, 0., 0, 0, ''
def there(): return bool(glob.glob(os.path.join(HERE, 'tts', '*.onnx')))
def load():
    global voice, used
    with lock:
        used = time.time()
        if voice is None:
            tts, gpu = os.path.join(HERE, 'tts'), os.path.join(HERE, 'gpu', 'nvidia')
            if tts not in sys.path: sys.path.insert(0, tts)
            import onnxruntime as o; from piper_tts import PiperVoice, PiperConfig
            o.set_default_logger_severity(3); file = sorted(glob.glob(os.path.join(tts, '*.onnx')))[0]
            try:
                for d in ('cuda_runtime', 'cublas', 'cufft', 'cudnn'): os.add_dll_directory(os.path.join(gpu, d, 'bin'))
                for d in (r'cuda_runtime\bin\cudart64_12', r'cublas\bin\cublasLt64_12', r'cublas\bin\cublas64_12', r'cufft\bin\cufft64_11', r'cudnn\bin\cudnn64_9'): ctypes.WinDLL(os.path.join(gpu, d + '.dll'))
                with open(file + '.json', encoding='utf-8') as f: conf = PiperConfig.from_dict(json.load(f))
                v = PiperVoice(config=conf, session=o.InferenceSession(file, providers=[('CUDAExecutionProvider', {'cudnn_conv_algo_search': 'DEFAULT'})])); v._run_options = None  # measured: faster for short sentences
                if v.session.get_providers()[0] != 'CUDAExecutionProvider': raise OSError
                list(v.synthesize('Done.'))
            except Exception: v = PiperVoice.load(file)
            voice = v
        return voice
def plain(t):  # what one would read out
    t = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', t); t = re.sub(r'https?://(?:www\.)?([^\s/)]+)\S*', r'\1', t)
    t = re.sub(r'\b[A-Za-z]:[\\/](?:[^\\/:*?"<>|\n`]+[\\/])*([^\\/:*?"<>|\n`\s]*)', r'\1', t)  # of a path only the last part
    t = re.sub(r'^\s*(?:[-*•]|#+)\s+', '', t, flags=re.M); t = re.sub(r'[*`#|]+|(?<!\w)_+|_+(?!\w)', '', t).replace('_', ' ')
    return ' '.join(x if x[-1] in '.!?:;,' else x + '.' for x in (y.strip() for y in t.split('\n')) if x)

# ---------------------------------------------------------------- this side: voice.py asks
child, door, last, saying = None, threading.Lock(), 0, 0  # saying: the number of the text that is being read, 0 when it is quiet
def listen(p):
    global saying
    for line in p.stdout:
        try: n = json.loads(line).get('end')
        except (ValueError, AttributeError): continue
        if n == saying: saying = 0
    if p is child: saying = 0  # it has ended
def tell(start=True, **what):
    global child
    with door:
        for _ in range(2):
            if child is None or child.poll() is not None:
                if not start: return
                child = subprocess.Popen([sys.executable.replace('pythonw', 'python'), os.path.join(os.path.dirname(os.path.abspath(__file__)), 'speech.py'), '--serve', HERE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding='utf-8', errors='replace', creationflags=0x08000000)
                threading.Thread(target=listen, args=(child,), daemon=True).start()
            try: child.stdin.write(json.dumps(what) + '\n'); child.stdin.flush(); return
            except OSError: child.kill(); child = None  # it was just ending
def warm(): there() and tell(load=1)
def talking(): return saying > 0
def stop():
    global saying
    if saying: saying = 0; tell(start=False, stop=1)
def say(text):  # a new text ends the one before
    global last, saying
    if there(): last += 1; saying = last; tell(say=plain(text), n=last)

# ---------------------------------------------------------------- the other side: the voice
def serve():
    global number, busy, used
    used = time.time()
    def idle():
        while True:
            time.sleep(5)
            if not busy and time.time() - used > 300: os._exit(0)
    threading.Thread(target=idle, daemon=True).start()
    def early():
        try: load()
        except Exception: pass  # say() tries again and tells
    # reads from a copy: while a thread waits at the real input, Windows holds up every library that is being loaded
    orders = open(os.dup(0), encoding='utf-8'); none = os.open(os.devnull, os.O_RDONLY); os.dup2(none, 0); os.close(none)
    for line in orders:
        d = json.loads(line); used = time.time()
        if 'say' in d: number = d['n']; busy += 1; threading.Thread(target=run, args=(d['say'], d['n']), daemon=True).start()
        elif 'stop' in d: number = -1
        else: threading.Thread(target=early, daemon=True).start()
    os._exit(0)  # voice.py has ended
def run(text, me):
    global busy, used, error
    out = p = None
    try:
        v = load(); import pyaudio
        for c in v.synthesize(text):
            if me != number: break
            if out is None: p = pyaudio.PyAudio(); out = p.open(format=pyaudio.paInt16, channels=1, rate=c.sample_rate, output=True)
            b, n = c.audio_int16_bytes, c.sample_rate // 20 * 2  # pieces of a twentieth of a second, so that it can be stopped
            for i in range(0, len(b), n):
                if me != number: break
                out.write(b[i:i + n])
        if out and me == number: time.sleep(out.get_output_latency())
    except Exception as e: error = f'{type(e).__name__}: {e}'
    finally:
        try: out and out.close(); p and p.terminate()
        finally: used = time.time(); busy -= 1; print(json.dumps({'end': me, 'error': error}), flush=True)
if __name__ == '__main__':
    if not sys.argv[1:]: print(__doc__); sys.exit(2)
    if sys.argv[1] == '--serve': HERE = sys.argv[2]; serve()
    run(plain(' '.join(sys.argv[1:])), number)
    print('on the ' + ('graphics card' if voice and voice.session.get_providers()[0].startswith('CUDA') else 'processor'), flush=True); os._exit(0)
