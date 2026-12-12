"""pack.py - game packs: one folder per game in packs/, holding everything the AI needs to run that game with nobody
at the PC (pack.json, plus any tool the pack ships, such as a save swapper).

pack.json fields (every one is checked by check(); "say" lines are plain words for the person):
  name, label        the folder's name, and the game's name as a person reads it
  exe                the game's program name (what runs, what the meter and State-o-matiC look for)
  find_exe           where the game is: {"steam_app": <id>, "steam_folder": "<folder in steamapps/common>",
                     "rel": "<the program inside that folder>"} and/or {"globs": [...]}
  launch             {"program": <the launcher: a name found next to the game, in "find", or a pack tool>,
                     "find": [globs], "args": [...], "args_headset": [...], "env": {...},
                     "env_sim": {...}, "env_headset": {...} (added for that run only; null takes a value away),
                     "program_headset": <another launcher for a run in the real headset>,
                     "vrbench": true (VR Bench is switched on for the game first: its menus need its buttons)}
  vr_files           files a VR launch needs, relative to the launcher's folder (launch is refused without them)
  to_play            the steps from launch to play: a list of {"do": "key"|"connector_call"|"wait"|"vr_trigger"|
                     "route", ...}, or a Menu-o-matiC route name
  quit               the game's own quit: {"connector_console": "quit"}, {"bridge_cmd": "quit"} (the Game Bridge),
                     {"window_close": "<title start>"} (what its close button does) or {"route": "<name>"}; never a kill
  named_saves        a library of named saves (engine/saves.py); spots are its names, never slot numbers
  rules              Tefa's floors for the game in plain words (shown in the window, kept by the settings list)
  unchecked          what in this pack is a guess not yet seen working in the game, each in plain words
  settings           the knob list, in the profile format (knobs.py: ini, json, console_script, ask, gsa_option,
                     live_cvar, toml, env_script, bridge_value), each knob with "keep": the file the game reads at
                     its start, or null = lives only while the game runs
  spots_find         {"save_glob", "slot_re", "reach": "save_slot"} and/or {"levels": [...], "reach": "console"|...}
  swap_tool          the save swapper the pack ships (a file inside the pack), when spots are save slots
  godmode            null, or {"console": "<line>"}
  connector          {"name", "mcp_name", "mcp_command", "check_url", "get"}: the game's live connector
  crash_signs        {"log": <file>, "lines": [...]}: log lines that mean the known start crash
  log                the game's own log (a file or a pattern; default: the crash log), read by wait_log
  picture            {"w": <px>, "h": <px>} per eye, for the pretend headset
  settle             seconds the frame time must stay steady after arriving (default 5)
"""
import glob
import json
import os
import re

from engine import settings as C

PACKS_DIR = os.path.join(C.ROOT, "packs")
REQUIRED = [
    ("name", "no name"),
    ("label", "no label (the game's name as a person reads it)"),
    ("exe", "no program name (exe)"),
    ("find_exe", "no way to find the game on this PC (find_exe)"),
    ("launch", "no way to launch the game (launch)"),
    ("vr_files", "no list of the files a VR launch needs (vr_files)"),
    ("to_play", "no way from the launch into play (to_play)"),
    ("quit", "no way to quit the game by its own means"),
    ("settings", "no settings to tune"),
    ("spots_find", "no way to find the game's spots (spots_find)"),
    ("connector", "no live connector named (connector)"),
    ("crash_signs", "no crash signs (crash_signs: the log lines that mean the known start crash)"),
    ("picture", "no headset picture size for the pretend headset (picture)"),
]


def packs_dir():
    return os.environ.get("OPTIMIZER_PACKS_DIR") or PACKS_DIR


def drafts_dir():
    """Packs an AI drafted ("learn this game"), waiting for a person's check: <OPTIMIZER_DIR>/drafts."""
    return os.path.join(C.base_dir(), "drafts")


def pack_dir(name):
    d = os.path.join(packs_dir(), name)
    if not os.path.isfile(os.path.join(d, "pack.json")) and os.path.isfile(os.path.join(drafts_dir(), name, "pack.json")):
        return os.path.join(drafts_dir(), name)
    return d


def list_packs():
    out = set()
    for d in (packs_dir(), drafts_dir()):
        if os.path.isdir(d):
            out |= {n for n in os.listdir(d) if os.path.isfile(os.path.join(d, n, "pack.json"))}
    return sorted(out)


def load(name):
    path = os.path.join(pack_dir(name), "pack.json")
    if not os.path.isfile(path):
        raise SystemExit(f"optimizer: there is no game pack '{name}' (there are: {', '.join(list_packs()) or 'none'})")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def check(pack):
    """Every problem in plain words; an empty list = the pack is complete."""
    out = [say for key, say in REQUIRED if (key not in pack or pack[key] in ("", [], {}))
           and not (key == "spots_find" and pack.get("named_saves"))]
    if "godmode" not in pack:
        out.append("no god mode entry (null when the game has none)")
    knobs = (pack.get("settings") or {}).get("knobs") or []
    if pack.get("settings"):
        out += C.check_profile(pack["settings"])
    for k in knobs:
        kid = k.get("id", "?")
        if "keep" not in k:
            out.append(f"{kid}: does not say where it lasts (keep: the file the game reads at its start, or null)")
        keep = k.get("keep")
        if k.get("kind") == "bridge_value" and keep is not None and not isinstance(keep, dict):
            out.append(f"{kid}: a live Game Bridge value's lasting home needs its kind (keep: {{kind, file, key}})")
        if isinstance(keep, dict) and (keep.get("kind") not in C.KINDS or keep.get("kind") in C.NO_FILE_KINDS
                                       or not keep.get("file")):
            out.append(f"{kid}: keep names a kind of setting with a file (toml, env_script, ini ...) and its file")
        if k.get("kind") in ("live_cvar", "bridge_value") and (not k.get("live_safe") or k.get("rebuilds")):
            out.append(f"{kid}: lives only in the running game but is not marked safe to change live")
    if pack.get("swap_tool") and not os.path.isfile(os.path.join(pack_dir(pack.get("name", "")), pack["swap_tool"])):
        out.append(f"the save swapper {pack['swap_tool']} is not inside the pack")
    return out


# ---- standalone: can this pack run with no AI (runner/standalone.py)? -------------------------------------------
RUNNABLE = ("wait", "vr_press", "wait_log", "snapshot", "loop")
NEEDS_AI = ("connector_call", "key", "route", "vr_trigger")


def standalone_problems(pack):
    """Why this pack cannot run with no AI ([] = it can)."""
    out = []

    def walk(steps, where):
        for s in steps or []:
            do = s.get("do")
            if do == "loop":
                if not s.get("until_log") or not s.get("max"):
                    out.append(f"{where}: a loop needs until_log and max")
                walk(s.get("steps"), where + " (loop)")
            elif do in NEEDS_AI and not s.get("optional"):
                out.append(f"{where}: a '{do}' step needs the AI (its connector): {s.get('say', '')[:80]}")
            elif do not in RUNNABLE + NEEDS_AI:
                out.append(f"{where}: a '{do}' step is not known to the standalone runner")
    to_play = pack.get("to_play")
    if isinstance(to_play, str):
        out.append("its way into play is a menu route name (needs a route player): not standalone yet")
    else:
        walk(to_play, "to_play")
    sf = pack.get("spots_find") or {}
    if sf.get("reach") == "agent_call" or sf.get("level_reach") == "agent_call":
        out.append("its spots are reached by a connector call the AI makes")
    if (pack.get("godmode") or {}).get("agent_call"):
        out.append("its god mode is a connector call")
    return out


def _steam_libraries():
    if os.environ.get("OPTIMIZER_STEAM_LIBS") is not None:
        return [p for p in os.environ["OPTIMIZER_STEAM_LIBS"].split(os.pathsep) if p]
    root = C.conf("steam_root") or C.steam_path()
    libs = [root]
    try:
        with open(os.path.join(root, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as f:
            libs += [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', f.read())]
    except OSError:
        pass
    seen, out = set(), []
    for p in libs:
        if os.path.normcase(p) not in seen:
            seen.add(os.path.normcase(p))
            out.append(p)
    return out


# ---- finding a game outside Steam (OPT-071, Tefa 2026-12-12: "must either locate installed games automatically or
# optionally have a button guide the app to the install folder") ------------------------------------------------------
FIND_DEPTH = 3                 # folders down from a picked (or store) folder the program is looked for


def _folders_path():
    return os.path.join(C.base_dir(), "game-folders.json")


def _saved_folders():
    try:
        with open(_folders_path(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def program_name(pack):
    fe = pack.get("find_exe") or {}
    return os.path.basename(fe.get("rel") or pack.get("exe") or "")


def _find_in(folder, pack, depth=FIND_DEPTH):
    """The game's program inside `folder`: at the pack's own place in it, else by its name up to `depth` folders down."""
    fe = pack.get("find_exe") or {}
    if fe.get("rel") and os.path.isfile(os.path.join(folder, fe["rel"])):
        return os.path.join(folder, fe["rel"])
    want = program_name(pack).lower()
    if not want or not os.path.isdir(folder):
        return None
    top = folder.rstrip("\\/").count(os.sep)
    for here, dirs, files in os.walk(folder):
        for f in files:
            if f.lower() == want:
                return os.path.join(here, f)
        if here.rstrip("\\/").count(os.sep) - top >= depth:
            dirs[:] = []
        dirs.sort()
    return None


def _store_roots():
    """Where other stores put their games: GOG's registry list, Epic's install manifests (OPTIMIZER_OTHER_ROOTS and
    OPTIMIZER_EPIC_MANIFESTS in tests)."""
    roots = []
    if os.environ.get("OPTIMIZER_OTHER_ROOTS") is not None:
        roots += [p for p in os.environ["OPTIMIZER_OTHER_ROOTS"].split(os.pathsep) if p]
    else:
        try:
            import winreg
            for key in (r"SOFTWARE\WOW6432Node\GOG.com\Games", r"SOFTWARE\GOG.com\Games"):
                try:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
                        for i in range(winreg.QueryInfoKey(k)[0]):
                            try:
                                with winreg.OpenKey(k, winreg.EnumKey(k, i)) as g:
                                    roots.append(winreg.QueryValueEx(g, "path")[0])
                            except OSError:
                                pass
                except OSError:
                    pass
        except ImportError:
            pass
    mdir = os.environ.get("OPTIMIZER_EPIC_MANIFESTS") or os.path.join(
        os.environ.get("ProgramData") or r"C:\ProgramData", "Epic", "EpicGamesLauncher", "Data", "Manifests")
    for item in glob.glob(os.path.join(mdir, "*.item")):
        try:
            with open(item, encoding="utf-8", errors="replace") as f:
                loc = json.load(f).get("InstallLocation")
            if loc:
                roots.append(loc)
        except (OSError, ValueError, AttributeError):
            pass
    return [r for r in roots if os.path.isdir(r)]


def set_folder(name, folder):
    """The window's "Find my game..." button: the folder the person picked, kept when the game's program is in it.
    Returns (ok, what to say, the program found or None)."""
    pack = load(name)
    folder = os.path.normpath(folder or "")
    label = pack.get("label", name).split(" (")[0]
    if not os.path.isdir(folder):
        return False, f"no such folder: {folder}", None
    exe = _find_in(folder, pack)
    if not exe:
        return False, (f"{program_name(pack)} is not in that folder (nor in the folders inside it): pick the folder "
                       f"{label} is installed in"), None
    saved = _saved_folders()
    saved[name] = folder
    os.makedirs(C.base_dir(), exist_ok=True)
    with open(_folders_path(), "w", encoding="utf-8") as f:
        json.dump(saved, f, indent=1)
    return True, f"found {label}: {exe}", exe


def exe_path(pack):
    """The game's program on this PC, or None: the folder the person picked first, then every Steam library, then
    other stores (GOG, Epic), then the pack's own search patterns."""
    fe = pack.get("find_exe") or {}
    mine = _saved_folders().get(pack.get("name", ""))
    if mine:
        hit = _find_in(mine, pack)
        if hit:
            return hit
    if fe.get("steam_folder") and fe.get("rel"):
        for lib in _steam_libraries():
            p = os.path.join(lib, "steamapps", "common", fe["steam_folder"], fe["rel"])
            if os.path.isfile(p):
                return p
    for root in _store_roots():
        hit = _find_in(root, pack, depth=2)
        if hit:
            return hit
    for g in fe.get("globs") or []:
        hits = glob.glob(os.path.expandvars(g))
        if hits:
            return max(hits, key=os.path.getmtime)        # several builds of a port: the newest one
    return None


def installed(pack):
    return exe_path(pack) is not None


def rows():
    """What the window lists: every pack with whether its game is here and whether the pack is complete."""
    out = []
    for name in list_packs():
        p = load(name)
        probs = check(p)
        out.append({"name": name, "label": p.get("label", name), "installed": installed(p),
                    "exe_name": program_name(p),
                    "complete": not probs, "problems": probs, "unchecked": len(p.get("unchecked") or []),
                    "draft": bool(p.get("draft")), "rules": p.get("rules") or [],
                    # guided mode (OPT-070): the person drives the game, so every complete pack runs with no AI;
                    # standalone_problems() still tells runner/standalone.py's robot route (showcase, tests) apart
                    "standalone": True, "needs_ai": []})
    return out
