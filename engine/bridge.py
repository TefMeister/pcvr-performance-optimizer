"""bridge.py - a small client for our MCP Game Bridge (TefMeister's mcp-game-bridge-cubed, private), so a setting can
be read and changed live in a game whose mod carries the bridge (our own-engine ports: The Darkness, Condemned 2,
Prototype, Hard Reset). Standard library only.

The bridge is a named pipe \\\\.\\pipe\\mcp-game-bridge-<pid> opened by the game's mod. One request per line:
    <id> get <name>          ->  <id> + <name>=<value>   then   <id> . ok        (or  <id> . err <why>)
    <id> set <name> <value>  ->  the same, with the new value
A value the mod gives as text comes back in quotes. Only `get` and `set` are used here: the toolbox never feeds input
or runs the mod's commands through this file (the AI drives menus with the bridge's own MCP tools, if the pack allows).

OPTIMIZER_BRIDGE_PIPE names the pipe outright (tests); otherwise the pipe of the game's own program is looked up.
"""
import os
import subprocess
import threading

from engine import settings as C

PREFIX = "mcp-game-bridge-"


def _pids(exe):
    """Process ids running a program of this name (tasklist), newest list order."""
    name = os.path.basename(exe or "")
    if not name or os.name != "nt":
        return []
    try:
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/NH", "/FO", "CSV"], capture_output=True,
                             text=True, timeout=15).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    pids = []
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) > 1 and parts[0].lower() == name.lower() and parts[1].isdigit():
            pids.append(int(parts[1]))
    return pids


def pipe_path(exe):
    """The bridge pipe of the game's program, or None when no bridge is listening for it."""
    if os.environ.get("OPTIMIZER_BRIDGE_PIPE"):
        return os.environ["OPTIMIZER_BRIDGE_PIPE"]
    try:
        open_pipes = {n for n in os.listdir(r"\\.\pipe") if n.startswith(PREFIX)}
    except OSError:
        return None
    for pid in _pids(exe):
        if PREFIX + str(pid) in open_pipes:
            return r"\\.\pipe" + "\\" + PREFIX + str(pid)
    return None


def _request(path, line):
    """(ok, [reply lines], error). Raises OSError when the pipe cannot be opened."""
    with open(path, "r+b", buffering=0) as f:
        f.write(("1 " + line + "\n").encode("utf-8"))
        buf, lines = b"", []
        while True:
            chunk = f.read(65536)
            if not chunk:
                return False, lines, "the game closed the bridge"
            buf += chunk
            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                parts = raw.decode("utf-8", "replace").rstrip("\r").split(" ", 2)
                if len(parts) < 2 or parts[0] != "1":
                    continue
                rest = parts[2] if len(parts) > 2 else ""
                if parts[1] == "+":
                    lines.append(rest)
                elif parts[1] == ".":
                    return rest.startswith("ok"), lines, (rest[4:] if rest.startswith("err ") else rest)


def request(exe, line, timeout=None):
    """(ok, reply lines, why) for one request; a bridge that is not there or does not answer in time is (False, [],
    why) in plain words, never an exception."""
    path = pipe_path(exe)
    if not path:
        return False, [], "no Game Bridge is listening for this game (is the game running with its mod?)"
    box = {}

    def go():
        try:
            box["r"] = _request(path, line)
        except OSError as e:
            box["r"] = (False, [], f"the Game Bridge did not answer ({e})")
    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(timeout or C.NET_TIMEOUT_S)
    return box.get("r") or (False, [], f"the Game Bridge did not answer within {timeout or C.NET_TIMEOUT_S:g} s")


def _value(lines, name):
    for ln in lines:
        k, sep, v = ln.partition("=")
        if sep and k.strip() == name:
            v = v.strip()
            return v[1:-1] if len(v) >= 2 and v[0] == v[-1] == '"' else v
    return None


def get(exe, name):
    """The value as text, or None."""
    ok, lines, _ = request(exe, "get " + name)
    return _value(lines, name) if ok else None


def set_value(exe, name, value):
    """(True, the value the game now holds) or (False, why)."""
    v = str(value)
    if any(c.isspace() for c in v) or '"' in v:
        return False, "a Game Bridge value may not hold spaces or quotes"
    ok, lines, why = request(exe, f"set {name} {v}")
    if not ok:
        return False, f"the game refused {name} = {v}: {why}"
    return True, _value(lines, name)
