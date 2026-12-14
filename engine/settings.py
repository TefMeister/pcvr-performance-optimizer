"""settings.py - where PCVR Performance Optimizer keeps things, its numbers (named once, each with why), and the per-game state.

Everything a run leaves is under %LOCALAPPDATA%\\TheOptimizer\\ (OPTIMIZER_DIR in tests):
  meter\\                 the frame meter's files (one CSV per VR session, <exe>.live.json while it runs)
  meter-layer\\           the installed copy of the meter (the DLL, its manifest, lanes_tune_meter.txt)
  <game>\\state.json      one game's tuning: its profile, each setting's step now and at the start, what was tried
  <game>\\backup\\        the game's own settings files as they were before PCVR Performance Optimizer first touched them
(The meter keeps its first name, lanes_tune_meter, from when it was built inside Lanes as Tune-o-matiC.)
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PROFILES_DIR = os.path.join(HERE, "profiles")
METER_SRC = os.path.join(ROOT, "meter")

# ---- the numbers, named once -----------------------------------------------------------------------------------
DEFAULT_TARGET_FPS = 72          # Tefa, 2026-11-21: "the graphics never go lower than 72fps"
TARGETS_HZ = (72, 80, 90, 100, 120, 144)   # the refresh rates a person can pick (Tefa 2026-12-12: "there has to be
#                                  option for the refresh rate up to 144"); a tour holds the picked one
HOLD_MISSED_PCT = 1.0            # a test holds when at most 1 frame in 100 was late ...
HOLD_LOW_SHARE = 0.95            # ... and the slowest 1% of frames still ran at 95% of the target rate (0.97 until
                                 # 0.1.26: Tefa's Village run 2026-12-14 went on to 90 a second for a target of 72 after
                                 # 90% picture size held every frame but read 69.5 against 69.8)
ROOM_FPS_SHARE = 1.15            # holding at 15% over the target with the slowest 1% at the target or above: room, even
                                 # with the card busy (the pretend headset lets a game run on past the target, so a busy
                                 # card there is not a full one: the same run sat at 90 with the card 91% busy)
ROOM_GPU_PCT = 80                # holding with the graphics card under 80% busy: room to make it look better
GPU_BOUND_PCT = 90               # failing with the card at 90% or more: the card is the limit (else the processor)
ROOM_WORK_SHARE = 0.75           # no card numbers: the game's own frame work under 75% of a frame counts as room
MIN_FRAMES = 300                 # fewer frames than this (about 4 s at 72 Hz) is too short to judge
MAX_STEPS = 40                   # a tuning that has not settled after this many changes stops and says so
NVSMI_EVERY_S = 1.0              # one graphics-card sample a second while measuring
NET_TIMEOUT_S = 3                # a live change sent to a game's connector gives up after this
SETTLE_FPS_SHARE = 0.05         # settled: the live frame rate moves by at most 5% between readings
NET_DOWN_HOLD_S = 5              # a connector that did not answer is not asked again for 5 s
LOOK_STEPS = 12                  # the look-around turns a full circle in 12 steps of 30 degrees ...
LOOK_STEP_S = float(os.environ.get("OPTIMIZER_LOOK_STEP_S") or 2.5)   # ... 2.5 s each (30 s a spot: the heaviest
#                                  view is seldom straight ahead; the dry run shortens it)
LOOK_HEIGHT_M = 1.7              # the pretend head stands at a grown-up's eye height
WAIT_FOR_CSV_S = 5               # after a measuring window, how long to wait for the meter's file to show up
HEAD_WRITE_TRIES = 5             # the simulator may be reading the head file just then: try again this many times
STOPS_PER_SPOT = 3               # stops with no crash sign (F-037) before a spot is left
SPOT_CRASH_RETRIES = 1           # a spot whose start crashes is tried once more, then listed as unreachable
SPOT_DEATHS_UNSAFE = 2           # two deaths at one spot: unsafe, skipped and listed (god mode first, when there is one)
FINAL_LAP_ROUNDS = 2             # the final lap over every spot runs at most twice (a failing spot re-tunes once)
LOWER_HELP_MIN_FPS = 0.5         # F-037: a lowering must lift the average or the slowest 1% by this much ...
LOWER_HELP_MIN_LATE_PCT = 1.0    # ... or cut the late frames by this many points, or it is taken back
CONNECTOR_NOISE_MS = 0.2         # a connector costing less than this a frame is noise: nothing is subtracted
QUIT_WAIT_S = float(os.environ.get("OPTIMIZER_QUIT_WAIT_S") or 90)   # a game's own quit gets this long (SH2: ~10 s)
REPORTER_CLOSE_WAIT_S = 5        # a leftover crash reporter gets this long after a polite close (F-038)
LAUNCH_WAIT_S = 180              # a launch that shows no running game after this long counts as a failed launch
PREFLIGHT_FRESH_S = 3600         # a launch needs a preflight that passed within the last hour
CLAIM_FRESH_S = 12 * 3600        # a Lanes session's claim on a game counts for 12 hours (Lanes' own rule)
SETTLE_MAX_S = 60                # waiting for a spot to settle gives up after a minute
GUARD_UNEVEN_PTS = 3.0           # the stepping guard: a change that makes 3 more frames in 100 uneven is refused,
#                                  however much faster it is (Tefa: jitter and eye lag are never a price worth paying)
SURVEY_SPOTS_MAX = 2             # a report-only setting (an HD pack) is measured without it at the 2 worst spots
SURVEY_KEEP_MS = 0.5             # costing less than this a frame at a spot: "costs almost nothing here"
SURVEY_BIG_MS = 2.0              # costing more than this a frame: "costs a lot here"


GUIDED_MEASURE_S = float(os.environ.get("OPTIMIZER_GUIDED_MEASURE_S") or 30)   # guided mode (OPT-070): the person stands still while the meter measures this long
GUIDE_POLL_S = 0.5             # how often a guided step looks for the window's button press


def base_dir():
    return os.environ.get("OPTIMIZER_DIR") or os.path.join(
        os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "TheOptimizer")


def helpers_dir():
    """Menu-o-matiC and State-o-matiC: OPTIMIZER_HELPERS, else Lanes' copy when Lanes is installed, else our own
    copy that install.ps1 fetches (%LOCALAPPDATA%/TheOptimizer/helpers)."""
    if os.environ.get("OPTIMIZER_HELPERS"):
        return os.environ["OPTIMIZER_HELPERS"]
    import glob
    lanes = sorted(glob.glob(os.path.join(os.path.expanduser("~"), ".claude", "plugins", "cache", "lanes-plugin",
                                          "lanes", "*", "tools", "menu-o-matic")))
    return lanes[-1] if lanes else os.path.join(base_dir(), "helpers")


def sim_data_dir():
    """The OpenXR Simulator's command folder (it reads head_pose_command.json from here)."""
    return os.environ.get("OPTIMIZER_SIM_DATA") or os.path.join(
        os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "OpenXR-Simulator")


def meter_dir():
    return os.path.join(base_dir(), "meter")


def layer_dir():
    return os.path.join(base_dir(), "meter-layer")


def game_dir(game):
    return os.path.join(base_dir(), slug(game))


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not s:
        raise SystemExit(f"optimizer: '{name}' is not a usable game name")
    return s


def conf(key, default=None):
    """One value from Lanes' lanes.conf when Lanes is on this PC (OPTIMIZER_LANES_CONF in tests); the last line
    naming it wins. Without Lanes every value is its default."""
    path = os.environ.get("OPTIMIZER_LANES_CONF") or os.path.join(os.path.expanduser("~"), ".claude", "lanes.conf")
    val = default
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.lstrip().startswith("#"):
                    continue
                m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_.-]*)\s*=\s*(.*?)\s*(#.*)?$", line)
                if m and m.group(1) == key:
                    val = m.group(2).strip().strip('"').strip("'")
    except OSError:
        pass
    return val


def target_hz(value):
    """A picked refresh rate as a number, or SystemExit in plain words when it is not one of TARGETS_HZ."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        v = None
    if v is None or int(v) != v or int(v) not in TARGETS_HZ:
        raise SystemExit(f"optimizer: the target must be one of {', '.join(map(str, TARGETS_HZ))} frames a second "
                         f"(the headset's refresh rate), not '{value}'")
    return float(v)


# ---- profiles --------------------------------------------------------------------------------------------------
def profiles_dir():
    return os.environ.get("OPTIMIZER_PROFILES_DIR") or PROFILES_DIR


def profile_names():
    return sorted(n[:-5] for n in os.listdir(profiles_dir()) if n.endswith(".json"))


def load_profile(name):
    path = os.path.join(profiles_dir(), name + ".json")
    if not os.path.isfile(path):
        raise SystemExit(f"optimizer: no profile '{name}' (there are: {', '.join(profile_names())})")
    with open(path, encoding="utf-8") as f:
        p = json.load(f)
    problems = check_profile(p)
    if problems:
        raise SystemExit(f"optimizer: profile '{name}' is broken: " + "; ".join(problems))
    return p


KINDS = ("ini", "json", "console_script", "ask", "gsa_option", "live_cvar", "toml", "env_script", "bridge_value",
         "mo2_mod", "method", "launch_choice")
NO_FILE_KINDS = ("ask", "live_cvar", "bridge_value", "method", "launch_choice")   # a menu setting, or a value that lives only in the running game


def check_profile(p):
    out = []
    ids = set()
    for k in p.get("knobs", []):
        kid = k.get("id", "?")
        if kid in ids:
            out.append(f"{kid}: id used twice")
        ids.add(kid)
        if k.get("kind") not in KINDS:
            out.append(f"{kid}: kind must be one of {', '.join(KINDS)}")
        steps = k.get("steps") or []
        if len(steps) < 2:
            out.append(f"{kid}: needs two steps or more, cheapest first")
        if not 0 <= int(k.get("floor", 0)) < max(len(steps), 1):
            out.append(f"{kid}: floor is not one of its steps")
        for field in ("shows", "cost"):
            if not 0 <= int(k.get(field, -1)) <= 3:
                out.append(f"{kid}: {field} must be 0 (none) to 3 (a lot)")
        if k.get("kind") not in NO_FILE_KINDS and not k.get("file"):
            out.append(f"{kid}: a {k.get('kind')} setting needs its file")
        if k.get("kind") == "bridge_value" and k.get("live") != "game_bridge":
            out.append(f"{kid}: a bridge_value setting is read and changed through the Game Bridge (live: game_bridge)")
        if k.get("kind") == "method":
            ms = k.get("methods") or {}
            if set(map(str, steps)) != set(ms):
                out.append(f"{kid}: every way (step) needs its entry in methods, and nothing more")
            for st, m in ms.items():
                for s in m.get("set") or []:
                    if s.get("kind") not in KINDS or s.get("kind") in NO_FILE_KINDS or not s.get("file") or "value" not in s:
                        out.append(f"{kid}: way '{st}': each part says its kind, file, key and value")
                if not m.get("set"):
                    out.append(f"{kid}: way '{st}' changes nothing (its set is empty)")
        if k.get("kind") == "launch_choice" and (not k.get("env") or set(map(str, steps)) != set(k.get("values") or {})):
            out.append(f"{kid}: a launch choice names its variable (env) and a value for every step")
        if k.get("kind") == "mo2_mod" and [str(s) for s in steps] != ["off", "on"]:
            out.append(f"{kid}: a mod's steps are [\"off\", \"on\"]")
        if k.get("keys"):
            if k.get("kind") not in ("toml", "env_script"):
                out.append(f"{kid}: several keys at once only for toml and env_script settings")
            elif any(len(str(s).split(",")) != len(k["keys"]) for s in steps):
                out.append(f"{kid}: every step needs one value per key ({len(k['keys'])}, separated by commas)")
    return out


def game_running(exe):
    """Is the game's program running? (tasklist; OPTIMIZER_FAKE_RUNNING=1|0 in tests)"""
    fake = os.environ.get("OPTIMIZER_FAKE_RUNNING")
    if fake is not None and fake != "":
        return fake == "1"
    if os.environ.get("OPTIMIZER_RUNNING_FILE"):             # the pretend game keeps this file while it runs
        return os.path.isfile(os.environ["OPTIMIZER_RUNNING_FILE"])
    name = os.path.basename(exe or "")
    if not name:
        return False
    import subprocess
    try:
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/NH", "/FO", "CSV"],
                             capture_output=True, text=True, timeout=15,
                             creationflags=0x08000000 if os.name == "nt" else 0).stdout   # F-422: never a window
    except (OSError, subprocess.SubprocessError):
        return False
    return f'"{name.lower()}"' in out.lower()


def folder_processes(folder):
    """Program names running from inside this folder (the game's crash reporter, a helper it started): a game is only
    really closed when none is left (Tefa 2026-12-14: "make sure the game has actually stopped and the icon has
    disappeared from the task bar"). [] in tests and off Windows."""
    if os.environ.get("OPTIMIZER_FAKE_RUNNING") is not None or os.environ.get("OPTIMIZER_RUNNING_FILE") or os.name != "nt" \
            or not folder:
        return []
    import ctypes
    from ctypes import wintypes
    k32, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
    arr = (wintypes.DWORD * 4096)()
    got = wintypes.DWORD()
    if not psapi.EnumProcesses(arr, ctypes.sizeof(arr), ctypes.byref(got)):
        return []
    want = os.path.normcase(os.path.abspath(folder)).rstrip("\\") + "\\"
    names = []
    for pid in arr[:got.value // ctypes.sizeof(wintypes.DWORD)]:
        h = k32.OpenProcess(0x1000, False, pid)              # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            continue
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                path = os.path.normcase(buf.value)
                if path.startswith(want):
                    names.append(os.path.basename(buf.value))
        finally:
            k32.CloseHandle(h)
    return sorted(set(names))


def steam_path():
    """Steam's folder from the registry (where Steam itself says it is), else its usual place."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            return os.path.normpath(winreg.QueryValueEx(k, "SteamPath")[0])
    except (ImportError, OSError):
        return r"C:\Program Files (x86)\Steam"


def expand(text, game):
    """{exe_dir}, {exe_stem}, {steam} and %ENV% in a profile's file paths."""
    exe = game.get("exe") or ""
    rep = {
        "{exe_dir}": os.path.dirname(exe),
        "{exe_stem}": os.path.splitext(os.path.basename(exe))[0],
        "{steam}": conf("steam_root") or steam_path(),
    }
    for k, v in game.get("paths", {}).items():
        rep["{" + k + "}"] = v
    for k, v in rep.items():
        text = text.replace(k, v)
    return os.path.expandvars(text)


# ---- the state of one game's tuning ----------------------------------------------------------------------------
def state_path(game):
    return os.path.join(game_dir(game), "state.json")


def load_state(game):
    path = state_path(game)
    if not os.path.isfile(path):
        raise SystemExit(f"optimizer: '{game}' has not been started (python -m engine.cli start {game} --exe <the game's program>)")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_state(state):
    d = game_dir(state["game"])
    os.makedirs(d, exist_ok=True)
    tmp = state_path(state["game"]) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1)
    os.replace(tmp, state_path(state["game"]))


def note(state, text):
    state.setdefault("history", []).append({"when": time.strftime("%Y-%m-%d %H:%M:%S"), "what": text})


def say(*lines):
    for line in lines:
        print(line)
    sys.stdout.flush()
