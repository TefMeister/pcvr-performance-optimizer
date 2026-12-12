"""game.py - the toolbox's hands on the game: find the launcher, launch, quit by the game's own quit (never a kill),
the connector, save swaps through the pack's own swapper, the claim check, crash signs, and the toolbox log.

Every program this file starts is written to <OPTIMIZER_DIR>/<game>/toolbox.log first, so a run can always be read
back: what was started, with what, and when.
"""
import glob
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

from engine import bridge as BR
from engine import pack as P
from engine import saves as SV
from engine import settings as C

DETACHED = 0x00000008 | 0x00000200          # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP: the game outlives us
# A script (a .ps1 start script) is NOT started detached: PowerShell with no console at all does nothing and exits 0
# (found 2026-12-12, the first The Darkness tour: three starts, no game). Without a window it runs as it should.
NO_WINDOW = 0x08000000 | 0x00000200         # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP


def log(game, text):
    os.makedirs(C.game_dir(game), exist_ok=True)
    with open(os.path.join(C.game_dir(game), "toolbox.log"), "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")


def _x(text):
    return os.path.expandvars(text)


# ---- finding things --------------------------------------------------------------------------------------------
def launcher(pack, headset=False):
    """The launcher's full path, or None: the pack's search places, then beside the game, then inside the pack. With
    the real headset a pack may name its own launcher (program_headset: a start script without the pretend headset)."""
    la = dict(pack.get("launch") or {})
    if headset and la.get("program_headset"):
        la["program"], la["find"] = la["program_headset"], la.get("find_headset") or []
    for g in la.get("find") or []:
        hits = glob.glob(_x(g))
        if hits:
            return max(hits, key=os.path.getmtime)     # several releases of a mod: the newest one
    exe = P.exe_path(pack)
    prog = la.get("program") or ""
    if exe and prog and os.path.isfile(os.path.join(os.path.dirname(exe), prog)):
        return os.path.join(os.path.dirname(exe), prog)
    inside = os.path.join(P.pack_dir(pack["name"]), prog)
    return inside if prog and os.path.isfile(inside) else None


def missing_vr_files(pack, where):
    return [f for f in pack.get("vr_files") or [] if not os.path.isfile(os.path.join(os.path.dirname(where), f))]


def claimed_by(pack):
    """Who holds this game (a modding session), or None. Lanes' claim when Lanes is set up here, else our own file."""
    try:
        with open(os.path.join(C.base_dir(), "claim.json"), encoding="utf-8") as f:
            c = json.load(f)
        if c.get("game") == pack["name"]:
            return c.get("by") or "another session"
    except (OSError, ValueError):
        pass
    prefix = pack.get("lanes_prefix")
    if os.environ.get("OPTIMIZER_RUN_BY_LANES_SESSION") == prefix:
        return None                    # the Lanes session holding the game started this run itself (a Tester job)
    mem = C.conf("claude_memory") or (os.path.join(C.conf("root"), "claude-memory") if C.conf("root") else None)
    if mem and prefix:
        try:
            with open(os.path.join(mem, "status", prefix + ".md"), encoding="utf-8") as f:
                for line in f:
                    if line.startswith("LIVE:"):
                        parts = line.split()
                        stamp = time.mktime(time.strptime(" ".join(parts[2:4]), "%Y-%m-%d %H:%M"))
                        if time.time() - stamp < C.CLAIM_FRESH_S:
                            return f"a Lanes session ({parts[1]} since {' '.join(parts[2:4])})"
        except (OSError, ValueError, IndexError):
            pass
    return None


# ---- the connector ---------------------------------------------------------------------------------------------
def _base():
    return (os.environ.get("OPTIMIZER_UEVR_BASE") or "http://127.0.0.1:8899").rstrip("/")


def _kind(pack):
    """How the toolbox itself talks to the game: "uevr_http" (UEVR-MCP's local port, the default), "game_bridge" (our
    MCP Game Bridge's pipe), or "none" (only the AI talks to the connector, through its own MCP tools)."""
    return (pack.get("connector") or {}).get("kind", "uevr_http")


def connector_up(pack):
    if _kind(pack) == "game_bridge":
        ok, _, _ = BR.request(P.exe_path(pack) or pack["exe"], "ping")
        return ok
    if _kind(pack) == "none":
        return None                    # not known to the toolbox: the AI checks with the connector's own tools
    url = _x((pack.get("connector") or {}).get("check_url") or (_base() + "/api/console/cvar?name=r.ScreenPercentage"))
    try:
        with urllib.request.urlopen(url, timeout=C.NET_TIMEOUT_S):
            return True
    except urllib.error.HTTPError:
        return True                    # it answered
    except OSError:
        return False


def console(game, line, pack=None):
    """One console line to the running game through its connector. (ok, what it said)"""
    log(game, f"console: {line}")
    if pack is not None and _kind(pack) == "game_bridge":
        ok, lines, why = BR.request(P.exe_path(pack) or pack["exe"], line)
        return ok, "; ".join(lines) or why
    if pack is not None and _kind(pack) == "none":
        return False, "the toolbox has no way to the game's console in this pack: the AI's connector does that"
    body = json.dumps({"command": line}).encode()
    req = urllib.request.Request(_base() + "/api/console/command", data=body,
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=C.NET_TIMEOUT_S) as r:
            return 200 <= r.status < 300, r.read(300).decode("utf-8", "replace")
    except OSError as e:
        return False, f"the connector did not answer ({e})"


# ---- launch and quit -------------------------------------------------------------------------------------------
def launch(pack, where, headset=False, extra_env=None):
    la = pack.get("launch") or {}
    args = list(la.get("args_headset" if headset else "args") or [])
    cmd = ([sys.executable, where] if where.lower().endswith(".py") else [where]) + args
    if where.lower().endswith(".ps1"):
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", where] + args
    env = dict(os.environ)
    env.update({k: _x(str(v)) for k, v in (la.get("env") or {}).items()})
    for k, v in ((la.get("env_headset") if headset else la.get("env_sim")) or {}).items():
        if v is None:
            env.pop(k, None)
        else:
            env[k] = _x(str(v))
    spot_env = launch_env(pack)
    env.update(spot_env)
    env.update({k: str(v) for k, v in (extra_env or {}).items()})
    if la.get("vrbench"):
        ok, said = vrbench("start", pack)
        log(pack["name"], f"launch: VR Bench on for the game first: {said}")
        if ok:
            with open(_vb_mark(pack), "w", encoding="utf-8") as f:
                json.dump({"when": time.time()}, f)
        if not ok:
            raise RuntimeError("VR Bench could not be switched on for the game (its menus need its buttons): " + said)
    log(pack["name"], "launch: " + (cmd if isinstance(cmd, str) else " ".join(cmd)) + (f"  (the spot's values: {', '.join(spot_env)})" if spot_env else ""))
    script = where.lower().endswith((".ps1", ".bat", ".cmd"))
    kw = {"creationflags": NO_WINDOW if script else DETACHED} if os.name == "nt" else {"start_new_session": True}
    if os.name == "nt" and not script and not where.lower().endswith(".py"):
        # F-395 (the Village Stop test, 2026-12-12): a program started straight from here is a child of the runner,
        # and Stop ends the runner's whole process tree, so the game was force-closed with it. Started through a
        # short-lived `cmd /c start`, the game belongs to no one here: Stop can only close it by its own quit.
        q = lambda c: f'"{c}"' if (" " in c or not c) else c
        cmd = f'cmd /c start "" /D {q(os.path.dirname(where))} ' + " ".join(q(c) for c in cmd)   # one string: cmd's own
        kw = {"creationflags": NO_WINDOW}                                                         # quoting, not Python's
    subprocess.Popen(cmd, cwd=os.path.dirname(where), env=env, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
    _mark_log_start(pack)


def wait_running(pack, want, seconds):
    exe = P.exe_path(pack) or pack["exe"]
    t0 = time.time()
    while time.time() - t0 < seconds:
        if C.game_running(exe) == want:
            return True
        time.sleep(0.25)
    return C.game_running(exe) == want


def quit_game(pack):
    """The game's own quit, then a wait. Never a kill: a game that will not close is reported, not ended."""
    q = pack.get("quit") or {}
    exe = P.exe_path(pack) or pack["exe"]
    if not C.game_running(exe):
        vrbench_off(pack)
        return True, "the game was not running"
    if q.get("bridge_cmd"):
        log(pack["name"], f"quit: the game's own quit through the Game Bridge ({q['bridge_cmd']})")
        ok, _, why = BR.request(exe, q["bridge_cmd"])
        if not ok and q.get("window_close") is not None:
            ok, why = close_window(exe, q.get("window_close") or None)
            log(pack["name"], f"quit: the bridge did not answer, the game's own window was asked to close: {why}")
        if not ok:
            return False, f"the game's own quit could not be sent: {why}. Not killed: it is still running"
    elif q.get("window_close") is not None:
        ok, which = close_window(exe, q.get("window_close") or None)
        log(pack["name"], f"quit: the game's own window asked to close ({which})")
        if not ok and wait_running(pack, False, C.QUIT_WAIT_S):
            # 2026-12-12 (the Village Stop test): its window was already gone while the program was still closing
            # (a quit asked a moment before): it closed by itself, so that is a quit, not a refusal
            vrbench_off(pack)
            return True, "the game closed (it was already closing by its own quit)"
        if not ok:
            return False, f"the game's own window could not be asked to close: {which}. Not killed: still running"
    elif q.get("connector_console"):
        log(pack["name"], f"quit: the game's own quit through the connector ({q['connector_console']})")
        ok, said = console(pack["name"], q["connector_console"], pack)
        if not ok:
            return False, f"the game's own quit could not be sent: {said}. Not killed: it is still running"
    elif q.get("route"):
        helper = os.path.join(C.helpers_dir(), "menu_o_matic.py")
        log(pack["name"], f"quit: the menu route {q['route']} ({helper})")
        subprocess.run([sys.executable, helper, "run", q["route"]], capture_output=True, timeout=300)
    else:
        return False, "the pack has no quit of the game's own: not killed, still running"
    if wait_running(pack, False, C.QUIT_WAIT_S):
        vrbench_off(pack)
        return True, "the game closed by its own quit"
    return False, (f"the game is still running {C.QUIT_WAIT_S:g} s after its own quit. It was NOT killed; "
                   f"it needs the person")


# ---- a spot given at launch (a developer-menu level jump) --------------------------------------------------------
def _env_file(pack):
    return os.path.join(C.game_dir(pack["name"]), "launch_env.json")


def set_launch_env(pack, values):
    os.makedirs(C.game_dir(pack["name"]), exist_ok=True)
    with open(_env_file(pack), "w", encoding="utf-8") as f:
        json.dump(values or {}, f)


def launch_env(pack):
    try:
        with open(_env_file(pack), encoding="utf-8") as f:
            return {str(k): str(v) for k, v in json.load(f).items()}
    except (OSError, ValueError, AttributeError):
        return {}


# ---- VR Bench: the pretend controllers' buttons (Lanes' VR Bench, TefMeister/vr-bench) -----------------------------
def vrbench_dir():
    """VR Bench's Python side: OPTIMIZER_VRBENCH, else Lanes' copy (the test branch first, then the installed plugin)."""
    if os.environ.get("OPTIMIZER_VRBENCH"):
        return os.environ["OPTIMIZER_VRBENCH"]
    home = os.path.expanduser("~")
    cands = [os.path.join(home, "github-backups", "_lanes-next-wt", "plugins", "lanes", "tools", "vrbench")]
    cands += sorted(glob.glob(os.path.join(home, ".claude", "plugins", "cache", "lanes-plugin", "lanes", "*", "tools",
                                           "vrbench")), reverse=True)
    for c in cands:
        if os.path.isfile(os.path.join(c, "vrbench.py")):
            return c
    return None


def _vb_mark(pack):
    return os.path.join(C.game_dir(pack["name"]), "vrbench_on.json")


def vrbench_off(pack):
    """VR Bench off again, and the one-game lock its start took given back, when this toolbox switched it on (a quit,
    a stop, a launch that never started the game). (ok, what it said); nothing to do: (True, "").
    The pretend headset's own settings are put back here too (a headset profile set it for the run)."""
    from engine import headsets as H
    back = H.sim_restore(pack["name"])
    if back:
        log(pack["name"], back)
    if not os.path.isfile(_vb_mark(pack)):
        return True, ""
    ok, said = vrbench("stop", pack)
    d = vrbench_dir()
    if d and not os.environ.get("OPTIMIZER_FAKE_VRBENCH"):
        clash = os.path.join(os.path.dirname(d), "clash.py")
        if os.path.isfile(clash):
            subprocess.run([sys.executable, clash, "release", "live"], capture_output=True, text=True, timeout=60)
    try:
        os.remove(_vb_mark(pack))
    except OSError:
        pass
    log(pack["name"], f"VR Bench switched off again: {said}")
    return ok, said


def vrbench(action, pack):
    """(ok, what it said) for `vrbench.py start <the game's program>` / `stop`."""
    d = vrbench_dir()
    if not d:
        return False, "VR Bench is not on this PC (it comes with Lanes: github.com/TefMeister/lanes-plugin)"
    args = [sys.executable, os.path.join(d, "vrbench.py"), action]
    if action == "start":
        args.append(P.exe_path(pack) or pack["exe"])
    if os.environ.get("OPTIMIZER_FAKE_VRBENCH"):            # tests: nothing real is switched
        return True, f"(pretend) vrbench {action}"
    r = subprocess.run(args, capture_output=True, text=True, timeout=120)
    said = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode == 0, said[-1] if said else ""


VR_BUTTONS = ("a", "b", "x", "y", "menu", "trigger", "squeeze", "stick_click")
VR_STICK = {"up": (0.0, 1.0), "down": (0.0, -1.0), "left": (-1.0, 0.0), "right": (1.0, 0.0)}
_PRESS = """
import sys, time
sys.path.insert(0, sys.argv[1])
import vb_input as I, vb_settings as S
what, secs, side = sys.argv[2], float(sys.argv[3]), sys.argv[4]
hand = S.HAND_LEFT if side == "left" else S.HAND_RIGHT
STICK = {"up": (0.0, 1.0), "down": (0.0, -1.0), "left": (-1.0, 0.0), "right": (1.0, 0.0)}
def put(on):
    kw = {}
    if what in STICK: kw["stick"] = list(STICK[what]) if on else [0.0, 0.0]
    elif what in ("trigger", "squeeze"): kw[what] = 1.0 if on else 0.0
    else: kw[what] = bool(on)
    I.write(I.Input().mode(poses="pass", buttons="set").hand(hand, **kw))
put(True); time.sleep(secs); put(False); time.sleep(0.15)
"""


def vr_press(game, button, seconds, hand):
    """One press of a pretend controller's button (or one push of its stick), through VR Bench's input file."""
    d = vrbench_dir()
    if not d:
        return False, "VR Bench is not on this PC"
    log(game, f"vr_press: {button} {seconds:g} s {hand}")
    if os.environ.get("OPTIMIZER_FAKE_VRBENCH"):
        return True, f"(pretend) pressed {button}"
    r = subprocess.run([sys.executable, "-c", _PRESS, d, button, str(seconds), hand], capture_output=True, text=True,
                       timeout=seconds + 30)
    return r.returncode == 0, (r.stderr.strip().splitlines() or ["pressed"])[-1]


# ---- the game's own window -----------------------------------------------------------------------------------------
def _pids(exe):
    name = os.path.basename(exe or "")
    if os.name != "nt" or not name:
        return []
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"], capture_output=True,
                         text=True).stdout
    return [int(ln.split('","')[1]) for ln in out.splitlines() if ln.lower().startswith('"' + name.lower())]


def close_window(exe, title_start=None):
    """Ask the game's own window to close (WM_CLOSE: what its close button does). Never the pretend headset's preview
    window ("OpenXR Simulator ..."), which the same program owns. (asked, which window)"""
    if os.environ.get("OPTIMIZER_FAKE_WINDOW_CLOSE") is not None:
        return os.environ["OPTIMIZER_FAKE_WINDOW_CLOSE"] == "1", "(pretend) window"
    import ctypes
    import ctypes.wintypes as W
    user32 = ctypes.windll.user32
    pids, found = set(_pids(exe)), []

    @ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def each(hwnd, _):
        pid = W.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buf, 256)
            t = buf.value
            # F-395: the preview's title changes ("[Screenshot saved -> ...] OpenXR Simulator - ..."), and closing the
            # preview ends the whole program at once: anything naming the simulator is never the game's window
            if t and "OpenXR Simulator" not in t and (not title_start or t.startswith(title_start)):
                found.append((hwnd, t))
        return True
    user32.EnumWindows(each, 0)
    if not found:
        return False, "no window of the game was found"
    user32.PostMessageW(found[0][0], 0x0010, 0, 0)
    return True, found[0][1]


# ---- save swaps (the pack's own swapper, or the named-save library) ---------------------------------------------
def _swap(pack, *args):
    tool = os.path.join(P.pack_dir(pack["name"]), pack.get("swap_tool") or "")
    if not pack.get("swap_tool") or not os.path.isfile(tool):
        return False, "this pack has no save swapper"
    log(pack["name"], "swap: " + " ".join(args))
    r = subprocess.run([sys.executable, tool, *args], capture_output=True, text=True, timeout=120)
    said = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode == 0, said[-1] if said else ""


def has_swap(pack):
    return bool(pack.get("swap_tool") or pack.get("named_saves"))


def swap_in_force(pack):
    if pack.get("named_saves"):
        return SV.in_force(pack)
    ok, said = _swap(pack, "status")
    return ok and "in force" in said and "no swap" not in said


def swap_start(pack, slot):
    if pack.get("named_saves"):
        try:
            return True, SV.start(pack, slot)
        except (SV.SaveError, OSError) as e:
            return False, str(e)
    return _swap(pack, "start", f"slot={slot}")


def swap_end(pack):
    if pack.get("named_saves"):
        try:
            return True, SV.end(pack)
        except (SV.SaveError, OSError) as e:
            return False, str(e)
    return _swap(pack, "end")


# ---- crash signs -----------------------------------------------------------------------------------------------
REPORTER_DEFAULT = "CrashReportClient.exe"     # Unreal's crash reporter; a pack names its own in crash_signs.reporter


def _reporter(pack):
    return (pack.get("crash_signs") or {}).get("reporter", REPORTER_DEFAULT) or ""


def crash_reporter_up(pack):
    """The crash reporter's name when one is running (a crash left it up), else None."""
    name = _reporter(pack)
    return f"{name} is up" if name and _up(name) else None


def close_crash_reporters(pack):
    """F-038/F-046: close crash reporter windows left from an earlier crash before a launch (two starts sat 3 minutes
    while one was up). A polite close first; the Unreal reporter ignores it (KNOWN.md 2026-11-21), so then it is ended:
    it is a leftover of a game that is already gone, never the game. How many were up."""
    name = _reporter(pack)
    if not name or not _up(name):
        return 0
    n = max(1, _count(name))
    log(pack["name"], f"launch: {n} crash reporter(s) ({name}) left up from an earlier crash: closing them first")
    if os.environ.get("OPTIMIZER_FAKE_REPORTER"):          # tests: nothing real is ever closed
        os.environ["OPTIMIZER_FAKE_REPORTER"] = "0"
        return n
    subprocess.run(["taskkill", "/IM", name], capture_output=True)
    if not _gone(name, C.REPORTER_CLOSE_WAIT_S):
        log(pack["name"], f"launch: {name} ignored the polite close: ended")
        subprocess.run(["taskkill", "/F", "/IM", name], capture_output=True)
        _gone(name, C.REPORTER_CLOSE_WAIT_S)
    return n


def _up(name):
    """Is a crash reporter running? Its own look (never the game's faked one); OPTIMIZER_FAKE_REPORTER=<count> in tests"""
    return _count(name) > 0


def _count(name):
    fake = os.environ.get("OPTIMIZER_FAKE_REPORTER")
    if fake is not None and fake != "":
        return int(fake)
    if os.name != "nt":
        return 0
    r = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"], capture_output=True, text=True)
    return sum(1 for ln in r.stdout.splitlines() if ln.lower().startswith(f'"{name.lower()}"'))


def _gone(name, seconds):
    t0 = time.time()
    while time.time() - t0 < seconds:
        if not _up(name):
            return True
        time.sleep(0.25)
    return not _up(name)

def _crash_pattern(pack):
    """The crash log's path, with {exe_dir} (a port's log sits beside its program) and %ENV% filled in."""
    return C.expand((pack.get("crash_signs") or {}).get("log") or "", {"exe": P.exe_path(pack) or ""})


def _is_pattern(p):
    return any(c in p for c in "*?[")


def _mark_log_start(pack):
    """Where the crash log stands at a launch: a file's size, or (a pattern: a game that starts a new log each run, or
    rotates it) the time, so only what this run wrote is read."""
    path = _crash_pattern(pack)
    if _is_pattern(path):
        m = {"pattern": path, "since": time.time() - 2}
    else:
        m = {"path": path, "from": os.path.getsize(path) if path and os.path.isfile(path) else 0}
    os.makedirs(C.game_dir(pack["name"]), exist_ok=True)
    with open(os.path.join(C.game_dir(pack["name"]), "crashlog.json"), "w", encoding="utf-8") as f:
        json.dump(m, f)


def _since_launch(m):
    if "pattern" in m:
        for p in sorted(glob.glob(m["pattern"]), key=os.path.getmtime):
            if os.path.getmtime(p) >= m["since"]:
                with open(p, encoding="utf-8", errors="replace") as f:
                    yield f.read()
        return
    with open(m["path"], encoding="utf-8", errors="replace") as f:
        f.seek(m["from"] if os.path.getsize(m["path"]) >= m["from"] else 0)
        yield f.read()


def log_has(pack, text):
    """Has the game's log (pack "log", else the crash log) said this since the last launch? A game whose log floods
    (The Darkness: ~1,200 lines a second) cannot be read through a connector's last-N-lines; this reads the files."""
    path = C.expand(pack.get("log") or (pack.get("crash_signs") or {}).get("log") or "", {"exe": P.exe_path(pack) or ""})
    try:
        with open(os.path.join(C.game_dir(pack["name"]), "crashlog.json"), encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError):
        return False
    m = dict(m)
    if _is_pattern(path):
        m = {"pattern": path, "since": m.get("since", 0)}
    try:
        return any(text in chunk for chunk in _since_launch(m))
    except (OSError, KeyError):
        return False


def crash_seen(pack):
    """The first crash-sign line written since the last launch, or None."""
    signs = (pack.get("crash_signs") or {}).get("lines") or []
    try:
        with open(os.path.join(C.game_dir(pack["name"]), "crashlog.json"), encoding="utf-8") as f:
            m = json.load(f)
        for text in _since_launch(m):
            for sign in signs:
                if sign in text:
                    return sign
    except (OSError, ValueError, KeyError):
        return None
    return None
