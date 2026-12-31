# claude-computer-use

Voice-controlled computer use for Windows, powered by [Claude Code](https://claude.com/claude-code). Hold a key, say what you want, and Claude does it in your apps, without a Claude Code window open.

An unofficial hobby project, not affiliated with or endorsed by Anthropic.

> [!WARNING]
> Claude acts in your apps on its own. A misheard word, or text on a web page that tricks the model, can lead to a real action. It is told not to delete, send, buy or change settings unless you clearly ask, but that is an instruction and not a hard block.

## What it does

- **Voice:** hold right Ctrl for two seconds, speak, let go. Speech becomes text on your own computer.
- **Typing:** click the orange cursor icon next to the clock (under "Show hidden icons") and type the request instead.
- **A session of its own:** it runs next to an open Claude Code chat, without waiting for it. It remembers earlier requests, so "now close it" works.
- **Quick:** a Claude is already started and waiting, and it can do several clear steps in one go.
- **Reads answers aloud (optional):** with a British voice, on your own computer.
- **Opus or Sonnet:** right-click the icon to choose the model.
- **Works in the background:** clicks, typing and scrolling go straight to the window, so your mouse and keyboard stay free. An orange cursor shows where Claude is.
- **Moves files** between folder windows and the desktop without your mouse. It never replaces an existing file there.
- **Drags** other things and hovers.
- **Uses the keyboard:** shortcuts, several keys at the same time, and keys held down.
- **Opens apps** and runs PowerShell commands, if you turn that on (see below).
- **Asks before it controls an app** for the first time. Terminals and password managers are blocked as windows.

## Install

You need Windows 10 or 11, Python 3.11 or newer, and Claude Code, installed and logged in. Built and tested on Windows 11 with Python 3.11.

```
git clone https://github.com/cuzi-can/claude-computer-use
cd claude-computer-use
pip install -r requirements.txt
wscript start-voice.vbs
```

The first voice command downloads the speech model.

### Faster speech recognition (optional)

With an NVIDIA graphics card, speech recognition can run there, with the same model. This puts the libraries (about 1.8 GB) into the folder `gpu`:

```
pip install --no-user --no-deps --target gpu nvidia-cublas-cu12 "nvidia-cudnn-cu12>=9,<10"
```

Without them it uses the processor. In the author's tests a short sentence took 0.1 to 0.2 seconds on an RTX 3080 and about 1.5 seconds on the processor.

### Answers read aloud (optional)

This puts [Piper](https://github.com/OHF-Voice/piper1-gpl) and the British voice Cori into the folder `tts` (about 110 MB):

```
pip install --no-user --no-deps --target tts piper-tts pathvalidate
curl.exe -L -o tts/en_GB-cori-medium.onnx https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_GB/cori/medium/en_GB-cori-medium.onnx
curl.exe -L -o tts/en_GB-cori-medium.onnx.json https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_GB/cori/medium/en_GB-cori-medium.onnx.json
python speech.py "Done. Your computer can talk now."
```

It runs on the processor, which is fast enough. For an NVIDIA graphics card, also run:

```
pip install --no-user --no-deps --target tts onnxruntime-gpu==1.26.0
pip install --no-user --no-deps --upgrade --target gpu nvidia-cublas-cu12 "nvidia-cudnn-cu12>=9,<10" nvidia-cuda-runtime-cu12 nvidia-cufft-cu12
```

Any other Piper voice works too: put its `.onnx` and `.onnx.json` into `tts` instead. `"speak": false` in `voice.json` turns the voice off.

### Start with Windows

To start it with Windows, put a shortcut to `start-voice.vbs` into your Startup folder (`shell:startup`).

## Use

| | |
|---|---|
| Give a command | Hold right Ctrl for two seconds, speak, let go |
| Type a command | Click the icon next to the clock, type, Enter |
| Choose the model | Right-click the icon |
| Cancel while speaking | Esc |
| Add a request while it works | Hold right Ctrl for two seconds, speak, let go. Claude gets it at its next step |
| Stop Claude, or the voice | Double-tap right Ctrl. While Claude works, the mouse in the top left corner stops it too |
| Without voice | `python alone.py "which windows are open?"` |
| End it | `python voice.py stop` |

To have requests typed into an open Claude Code chat instead, set `"chat": true` (see below). That needs exactly one chat open in a console window; otherwise it works on its own as usual.

## Settings

Create `voice.json` next to `voice.py`. Everything is optional:

```json
{ "hold": 2.0, "longest": 120, "model": "small.en", "chat": false, "gpu": true, "speak": true, "words": "names it should recognize, separated by commas" }
```

## Shell access (off by default)

Without it, Claude can only use apps that are already open. To let it open apps and run commands, add this to `voice.json`:

```json
{ "shell": true }
```

**Claude can then run any PowerShell command with your user rights, without asking.** Every command is written to `log.txt`. Restart it after changing this (`python voice.py stop`, then `wscript start-voice.vbs`). Remove the line and restart to turn it off again.

## Memory

All requests go into one chat until it has about 300,000 tokens; the next request then starts a new one. Restarting the program starts a new chat too. Stopping a request or changing the model does not.

A long chat uses more of your Claude usage and can be slower, because it is read again at every step. After a longer break that is not discounted. For less, lower `MEMORY` at the top of `alone.py`; with `MEMORY = 1` every request starts fresh.

## Privacy

- Sound is not saved or sent, and the voice that reads answers runs on your computer too. The text of your request goes to Claude, with pictures of the windows it looks at, file names and command output.
- Requests count towards your Claude usage. The Claude that waits costs nothing until you ask something.
- `log.txt` keeps every action and shell command on your computer. For typed text it only notes the length.
- `python desk.py forget` takes back all app permissions.

## Limits

- Windows must be open and not minimized. Some apps ignore background clicks; the real mouse is used for those, and for dropping files into other apps.
- Stopping does not undo what was already done.
- Speech recognition is set to English.

## Licence

[MIT](LICENSE)

Not part of this repository, and under their own licences: Piper (GPL-3.0) and the voice Cori, made from the [Hi-Fi Multi-Speaker English TTS Dataset](https://www.openslr.org/109/) (CC BY 4.0).

## Files

| | |
|---|---|
| `voice.py` | Key, microphone, speech to text, panel |
| `tray.py` | The icon next to the clock and its menu |
| `speech.py` | Reads answers aloud |
| `alone.py` | Starts Claude invisibly for one request |
| `desk_mcp.py` | The tools that Claude gets (MCP server) |
| `desk.py` | Windows, pictures, clicks, keys, permissions |
| `carry.ps1` | Moves files between folder windows |
| `cursor.py`, `make_cursors.py` | The orange cursor |
