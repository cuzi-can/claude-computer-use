# claude-computer-use

Voice-controlled computer use for Windows, powered by [Claude Code](https://claude.com/claude-code). Hold a key, say what you want, and Claude does it in your apps, without a Claude Code window open.

An unofficial hobby project, not affiliated with or endorsed by Anthropic.

> [!WARNING]
> Claude acts in your apps on its own. A misheard word, or text on a web page that tricks the model, can lead to a real action. It is told not to delete, send, buy or change settings unless you clearly ask, but that is an instruction and not a hard block.

## What it does

- **Voice:** hold right Ctrl for two seconds, speak, let go. Speech becomes text on your own computer.
- **Works in the background:** clicks, typing and scrolling go straight to the window, so your mouse and keyboard stay free. An orange cursor shows where Claude is.
- **Moves files** between folder windows and the desktop without your mouse. It never replaces an existing file there.
- **Drags** other things, hovers, and presses key combinations.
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

The first voice command downloads the speech model. To start it with Windows, put a shortcut to `start-voice.vbs` into your Startup folder (`shell:startup`).

## Use

| | |
|---|---|
| Give a command | Hold right Ctrl for two seconds, speak, let go |
| Cancel while speaking | Esc |
| Stop Claude while it works | Tap right Ctrl, or push the mouse into the top left corner |
| Without voice | `python alone.py "which windows are open?"` |
| End it | `python voice.py stop` |

If exactly one Claude Code chat is open in a console window, your words are typed into that chat instead.

## Settings

Create `voice.json` next to `voice.py`. Everything is optional:

```json
{ "hold": 2.0, "longest": 120, "model": "small.en", "words": "names it should recognize, separated by commas" }
```

## Shell access (off by default)

Without it, Claude can only use apps that are already open. To let it open apps and run commands, add this to `voice.json`:

```json
{ "shell": true }
```

**Claude can then run any PowerShell command with your user rights, without asking.** Every command is written to `log.txt`. It applies from the next request; remove the line to turn it off again.

## Privacy

- Sound is not saved or sent. The text of your request goes to Claude, with pictures of the windows it looks at, file names and command output.
- Requests count towards your Claude usage.
- `log.txt` keeps every action and shell command on your computer. For typed text it only notes the length.
- `python desk.py forget` takes back all app permissions.

## Limits

- Windows must be open and not minimized. Some apps ignore background clicks; the real mouse is used for those, and for dropping files into other apps.
- Stopping does not undo what was already done.
- Speech recognition is set to English.

## Licence

[MIT](LICENSE)

## Files

| | |
|---|---|
| `voice.py` | Key, microphone, speech to text, panel |
| `alone.py` | Starts Claude invisibly for one request |
| `desk_mcp.py` | The tools that Claude gets (MCP server) |
| `desk.py` | Windows, pictures, clicks, keys, permissions |
| `carry.ps1` | Moves files between folder windows |
| `cursor.py`, `make_cursors.py` | The orange cursor |
