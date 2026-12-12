"""knobs.py - reading and changing one game setting ("knob") the way its profile says, with a backup first.

Kinds of setting (a profile's "kind"):
  ini             a key in an .ini-style file; "section" is the whole header line as written ("[BetterVR][Settings]")
  json            a key in a JSON file, dotted for nesting ("steamvr.supersampleScale"); "also" sets fixed keys with it
  console_script  a file of console lines "<name> <value>" run when the game starts (UEVR's user_script.txt)
  ask             a setting only the game's own menu (or a launcher) can change: PCVR Performance Optimizer says which step to pick,
                  and `python -m engine.cli set <game> <knob> <step>` records what was picked
  gsa_option      one ("<key>", <n>) pair inside an .ini's GFXSettings=(GsaOptions=(...)) line (Silent Hill 2's own
                  options); "map" may give each step a display name ({"2": "Balanced"})
  live_cvar       a value that lives only in the running game (no file): read and changed through the connector
  toml            a key in a TOML file ("section": the table's name without brackets; none = the top of the file),
                  such as ReXGlue's draw_resolution_scale_x in a recompiled game's config; comments are kept
  env_script      a switch in a start script's environment: `$env:NAME = "value"` in a .ps1, `set NAME=value` in a
                  .bat/.cmd (our own ports' start scripts, such as The Darkness's DK_XR_EYE_LIGHT); a missing switch is
                  added just before the line that starts the game
  bridge_value    a value that lives only in the running game, read and changed through our MCP Game Bridge (the
                  mod's own `bridge_var`); "live": "game_bridge"
  mo2_mod         one mod switched on or off in a Mod Organizer 2 profile's modlist.txt ("+Name" on, "-Name" off);
                  steps ["off", "on"]. Mod Organizer must be closed when it is changed (it rewrites the file)
A knob with "report_only": true is never tuned and never applied: the tour measures the game without it at its worst
spots (one test each, then puts it back) and the result says what it costs there; the person decides (Tefa
2026-12-12, Fallout's HD packs: "it reports, Tefa decides").
  method          one way among several the picture is made: each step's "set" is a list of sub-settings of the file
                  kinds above (engine/methods.py)
  launch_choice   a value given to the game's start only (the OpenXR runtime): never written to a file
toml and env_script may set several keys with one step: "keys": ["draw_resolution_scale_x", "draw_resolution_scale_y"]
and steps such as "2,3" (one value per key, in order).
A knob with "live": "uevr_http" is read from, and may be sent to, the running game through the UEVR connector's local
port; "live": "game_bridge" through our MCP Game Bridge's pipe (engine/bridge.py). Flags (2026-11-21, from the Silent Hill 2 reader's findings):
  live_safe       may be changed while the game runs (without it a live change is refused, the file waits for a start)
  rebuilds        changing it live rebuilds something heavy (SH2's r.ScreenPercentage rebuilds DLSS): never live
  game_owned      the game writes its own value over the file at every start, so the file is never read for it
Start values come from the truth first (start_value): the running game, then the file (not for game_owned), then the
profile's default, else unknown.

Backups: the first time a file is changed for a game it is copied to <game>\\backup\\ with its checksum in
manifest.json; `python -m engine.cli undo <game>` puts every file back (or removes one that did not exist before).
"""
import hashlib
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request

from engine import bridge as BR
from engine import settings as C

UEVR_BASE = "http://127.0.0.1:8899"      # UEVR-MCP's local port
GSA_PAIR = r'\(\s*"{key}"\s*,\s*(-?\d+(?:\.\d+)?)\s*\)'


# ---- steps -----------------------------------------------------------------------------------------------------
def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def step_index(knob, value):
    """Which of the knob's steps a value is (exact, else the nearest number); None when it is none of them."""
    if value is None:
        return None
    steps = [str(s) for s in knob["steps"]]
    v = str(value).strip()
    for i, s in enumerate(steps):
        if s.lower() == v.lower():
            return i
    n = _num(v)
    nums = [_num(s) for s in steps]
    if n is None or any(x is None for x in nums):
        return None
    return min(range(len(nums)), key=lambda i: abs(nums[i] - n))


# ---- reading ---------------------------------------------------------------------------------------------------
def _read(path):
    try:
        with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:   # keep the file's line endings
            return f.read()
    except OSError:
        return None


def _subs(knob, step):
    """A method step's sub-settings, each a knob of its own kind with the one value as its only step."""
    out = []
    for i, s in enumerate(((knob.get("methods") or {}).get(str(step)) or {}).get("set") or []):
        sk = dict(s)
        sk.setdefault("id", f"{knob['id']}.{i}")
        sk.setdefault("label", knob["label"])
        sk["steps"] = [str(s["value"]), str(s["value"])]
        out.append(sk)
    return out


def get_value(knob, game):
    kind = knob["kind"]
    if kind == "launch_choice":
        return None
    if kind == "method":                   # the way whose every sub-setting matches the files now
        for step in knob["steps"]:
            subs = _subs(knob, step)
            if subs and all(str(get_value(s, game)) == str(s["steps"][0]) for s in subs):
                return str(step)
        return None
    if kind == "ask":
        return game.get("asked", {}).get(knob["id"])
    if kind in ("live_cvar", "bridge_value"):
        return None
    path = C.expand(knob["file"], game)
    text = _read(path)
    if text is None:
        return None
    if kind == "ini":
        sec, cur = knob.get("section"), None
        for line in text.splitlines():
            s = line.strip()
            if s.startswith("["):
                cur = s
                continue
            if (sec is None or cur == sec) and "=" in s:
                k, _, v = s.partition("=")
                if k.strip() == knob["key"]:
                    return v.strip()
        return None
    if kind == "json":
        try:
            d = json.loads(text)
        except ValueError:
            return None
        for part in knob["key"].split("."):
            if not isinstance(d, dict) or part not in d:
                return None
            d = d[part]
        return json.dumps(d) if isinstance(d, bool) else str(d)
    if kind == "gsa_option":
        m = _gsa_match(text, knob["key"])
        return m.group(1) if m else None
    if kind == "console_script":
        val = None
        for line in text.splitlines():
            parts = line.strip().split(None, 1)
            if len(parts) == 2 and parts[0].lower() == knob["key"].lower():
                val = parts[1].strip()
        return val
    if kind == "mo2_mod":
        for line in text.splitlines():
            if line[1:].strip() == knob["key"] and line[:1] in "+-":
                return "on" if line[0] == "+" else "off"
        return None
    if kind in ("toml", "env_script"):
        find = _toml_find if kind == "toml" else _env_find
        vals = []
        for key in _keys(knob):
            hit = find(text.splitlines(), knob, key, path)
            if hit is None:
                return None
            vals.append(hit[1])
        return ",".join(vals)
    return None


def _keys(knob):
    return list(knob.get("keys") or [knob["key"]])


def _split_value(value, n):
    """One step's value per key: "2,3" -> ["2", "3"] for two keys; one key takes the value whole."""
    parts = [p.strip() for p in str(value).split(",")] if n > 1 else [str(value)]
    if len(parts) != n:
        raise SystemExit(f"optimizer: the step '{value}' needs {n} values, one per key, separated by commas")
    return parts


# ---- TOML: `key = value  # comment`, tables `[name]` ---------------------------------------------------------------
_TOML_KEY = re.compile(r'^(\s*)([A-Za-z0-9_.-]+)(\s*=\s*)(.*)$')


def _cut_comment(rest):
    """(value text, comment with the space before it) from what follows `key =`; a # inside quotes is kept."""
    q = None
    for i, ch in enumerate(rest):
        if q:
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
        elif ch == "#":
            j = i
            while j > 0 and rest[j - 1] in " \t":
                j -= 1
            return rest[:j], rest[j:]
    return rest.rstrip(), rest[len(rest.rstrip()):]


def _toml_find(lines, knob, key, path=None):
    """(line index, value as text) of the key in the knob's table, or None. Quotes are taken off a string."""
    table, want = None, knob.get("section")
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("[") and not s.startswith("[["):
            table = s.strip("[]").strip()
            continue
        m = _TOML_KEY.match(line)
        if m and m.group(2) == key and table == want:
            v, _ = _cut_comment(m.group(4))
            v = v.strip()
            return i, (v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'" else v)
    return None


def _toml_text(old, value):
    """A value as TOML writes it: a string stays quoted (or is quoted when it is not a number or true/false)."""
    o = (old or "").strip()
    if o[:1] in ("\"", "'"):
        return o[0] + value + o[0]
    if value.lower() in ("true", "false") or _num(value) is not None:
        return value
    return '"' + value + '"'


def _toml_set(text, knob, values, nl):
    lines = text.splitlines()
    for key, value in zip(_keys(knob), values):
        hit = _toml_find(lines, knob, key)
        if hit is not None:
            i = hit[0]
            m = _TOML_KEY.match(lines[i])
            v, comment = _cut_comment(m.group(4))
            lines[i] = m.group(1) + m.group(2) + m.group(3) + _toml_text(v, value) + comment
            continue
        new = f"{key} = {_toml_text(None, value)}"
        sec = knob.get("section")
        if sec is None:                              # top level: before the first table
            at = next((i for i, l in enumerate(lines) if l.strip().startswith("[")), len(lines))
            lines.insert(at, new)
        else:
            start = next((i for i, l in enumerate(lines) if l.strip().strip("[]").strip() == sec
                          and l.strip().startswith("[")), None)
            if start is None:
                lines += ([""] if lines and lines[-1].strip() else []) + [f"[{sec}]", new]
            else:
                end = next((i for i in range(start + 1, len(lines)) if lines[i].strip().startswith("[")), len(lines))
                while end > start + 1 and not lines[end - 1].strip():
                    end -= 1
                lines.insert(end, new)
    return nl.join(lines) + nl


# ---- a start script's environment ---------------------------------------------------------------------------------
def _is_bat(path):
    return (path or "").lower().endswith((".bat", ".cmd"))


def _env_re(key, bat):
    k = re.escape(key)
    if bat:
        return re.compile(r'^(\s*set\s+"?)(' + k + r')=([^"\r\n]*?)("?\s*)$', re.I)
    return re.compile(r'^(\s*\$env:)(' + k + r')(\s*=\s*)(.*)$', re.I)


def _env_find(lines, knob, key, path):
    """(line index, value) of the switch: the first line that sets it at the script's top level (not indented), else
    the first that sets it anywhere; None when the script never sets it."""
    bat = _is_bat(path)
    rx = _env_re(key, bat)
    hits = [(i, rx.match(l)) for i, l in enumerate(lines) if rx.match(l)]
    if not hits:
        return None
    i, m = next(((i, m) for i, m in hits if not m.group(1)[:1].isspace()), hits[0])
    if bat:
        return i, m.group(3)
    v, _ = _cut_comment(m.group(4))
    v = v.strip()
    return i, (v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'" else v)


def _env_set(text, knob, values, nl, path):
    lines = text.splitlines()
    bat = _is_bat(path)
    for key, value in zip(_keys(knob), values):
        hit = _env_find(lines, knob, key, path)
        if hit is not None:
            i = hit[0]
            m = _env_re(key, bat).match(lines[i])
            if bat:
                lines[i] = m.group(1) + m.group(2) + "=" + value + m.group(4)
            else:
                _, comment = _cut_comment(m.group(4))
                lines[i] = m.group(1) + m.group(2) + m.group(3) + '"' + value + '"' + comment
            continue
        new = f"set {key}={value}" if bat else f'$env:{key} = "{value}"   # added by PCVR Performance Optimizer'
        starts = re.compile(r"start-process|\.exe\b|^\s*&\s|^\s*start\s", re.I)
        at = next((i for i, l in enumerate(lines) if starts.search(l) and not l.lstrip().startswith(("#", "rem", "::"))),
                  len(lines))
        lines.insert(at, new)
    return nl.join(lines) + nl


def _gsa_match(text, key):
    """The ("key", n) pair inside a GFXSettings=(GsaOptions=(...)) line; None when it is not there."""
    for m in re.finditer(r"^[ \t]*GFXSettings=.*$", text, re.M):
        p = re.compile(GSA_PAIR.format(key=re.escape(key)))
        hit = p.search(text, m.start(), m.end())
        if hit:
            return hit
    return None


_DOWN = {}      # connector address -> until when it is taken as not answering (a refused call costs ~2 s on Windows)


LIVE_WAYS = ("uevr_http", "game_bridge")


def live_value(knob, exe=None):
    """The setting's value in the running game, through the connector; None when it does not answer."""
    if knob.get("live") == "game_bridge":
        return BR.get(exe, knob["key"])
    if knob.get("live") != "uevr_http":
        return None
    base = _base()
    if _DOWN.get(base, 0) > time.time():
        return None
    url = base + "/api/console/cvar?name=" + urllib.parse.quote(knob["key"])
    try:
        with urllib.request.urlopen(url, timeout=C.NET_TIMEOUT_S) as r:
            d = json.loads(r.read(2000).decode("utf-8", "replace"))
    except urllib.error.HTTPError:
        return None                      # it answered: it just does not know that setting
    except (OSError, ValueError):
        _DOWN[base] = time.time() + C.NET_DOWN_HOLD_S
        return None
    for field in ("float", "value", "int", "string"):
        if isinstance(d, dict) and d.get(field) is not None:
            v = d[field]
            if isinstance(v, float) and v.is_integer():
                v = int(v)
            return str(v)
    return None


def kept(k):
    """The knob as written to its lasting home. "keep" is a file (the same kind and key there; a live_cvar's home is
    UEVR's console script), or {"kind", "file", "key" or "keys", "section"} when the home is another kind of setting
    (a live Game Bridge value kept as a start-script switch, say)."""
    kc = dict(k)
    keep = k["keep"]
    if isinstance(keep, dict):
        kc.update(keep)
        if "keys" not in keep and "key" in keep:
            kc.pop("keys", None)
        return kc
    kc["file"] = keep
    if kc["kind"] == "live_cvar":
        kc["kind"] = "console_script"
    return kc


def start_value(knob, game):
    """(value, where from): "live" (the running game), "file" (the game's own settings file), "default" (the
    profile's), or "unknown". A connector that does not answer is not an error: the next source is tried."""
    v = live_value(knob, game.get("exe"))
    if v is not None:
        return v, "live"
    if not knob.get("game_owned"):
        v = get_value(knob, game)
        if v is None and knob.get("kind") in C.NO_FILE_KINDS and isinstance(knob.get("keep"), dict):
            v = get_value(kept(knob), game)          # a live value read from its lasting home while the game is closed
        if v is not None:
            return v, "file"
    if "default" in knob:
        return str(knob["steps"][int(knob["default"])]), "default"
    return None, "unknown"


def shown(knob, value):
    """A step as a person reads it: "2 (Balanced)" when the knob maps it to a name."""
    name = (knob.get("map") or {}).get(str(value))
    return f"{value} ({name})" if name else str(value)


# ---- backups ---------------------------------------------------------------------------------------------------
def _manifest_path(game_name):
    return os.path.join(C.game_dir(game_name), "backup", "manifest.json")


def _load_manifest(game_name):
    try:
        with open(_manifest_path(game_name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def backup_once(game_name, path):
    man = _load_manifest(game_name)
    if path in man:
        return
    bdir = os.path.dirname(_manifest_path(game_name))
    os.makedirs(bdir, exist_ok=True)
    entry = {"existed": os.path.isfile(path)}
    if entry["existed"]:
        dest = os.path.join(bdir, f"{len(man):02d}_" + re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.basename(path)))
        shutil.copy2(path, dest)
        entry.update({"backup": dest, "sha256": _sha(dest)})
    man[path] = entry
    with open(_manifest_path(game_name), "w", encoding="utf-8") as f:
        json.dump(man, f, indent=1)


def restore_all(game_name):
    """Put every backed-up file back. Returns one line per file."""
    out = []
    for path, e in _load_manifest(game_name).items():
        if e.get("existed"):
            if _sha(e["backup"]) != e["sha256"]:
                out.append(f"NOT restored (the backup changed since it was made): {path}")
                continue
            shutil.copy2(e["backup"], path)
            out.append(f"restored: {path}")
        elif os.path.isfile(path):
            os.remove(path)
            out.append(f"removed (PCVR Performance Optimizer made it): {path}")
    return out


# ---- changing --------------------------------------------------------------------------------------------------
def _write(path, text):
    tmp = path + ".optimizer-tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(tmp, path)


def _json_value(v):
    try:
        return json.loads(v)
    except (TypeError, ValueError):
        return v


def set_value(knob, value, game, game_name):
    """Write one step. Returns (changed_file_or_None, a line for the person when the menu must do it)."""
    kind = knob["kind"]
    if kind == "launch_choice":
        return None, None                  # given to the next start only (toolbox/game.py's launch)
    if kind == "method":
        if str(value) not in [str(s) for s in knob["steps"]]:
            raise SystemExit(f"optimizer: {knob['label']}: there is no way '{value}'")
        last = None
        for s in _subs(knob, value):
            last, _ = set_value(s, s["steps"][0], game, game_name)
        return last, None
    if kind in ("live_cvar", "bridge_value"):
        return None, None             # nothing on disk: it is sent live (when safe) by the caller
    if kind == "ask":
        where = knob.get("where", "the game's own options")
        return None, f"set {knob['label']} to '{value}' in {where}, then: python -m engine.cli set {game_name} {knob['id']} {value}"
    path = C.expand(knob["file"], game)
    if kind in ("toml", "env_script") and not os.path.isfile(path):
        raise SystemExit(f"optimizer: {knob['label']}: {path} is not there (a {kind} setting is only changed in a file "
                         "that exists)")
    if kind == "console_script" and not os.path.isdir(os.path.dirname(path)):
        raise SystemExit(f"optimizer: {knob['label']}: the folder for {path} is not there (has the game run with UEVR once?)")
    backup_once(game_name, path)
    text = _read(path)
    nl = "\r\n" if text and "\r\n" in text else "\n"
    if kind == "gsa_option":
        m = _gsa_match(text or "", knob["key"])
        if not m:
            raise SystemExit(f"optimizer: {knob['label']}: no ({knob['key']}, ...) pair in {path}'s GFXSettings line")
        _write(path, text[:m.start(1)] + str(value) + text[m.end(1):])
    elif kind == "ini":
        _write(path, _ini_set(text or "", knob.get("section"), knob["key"], str(value), nl))
    elif kind == "json":
        d = json.loads(text) if text else {}
        _json_set(d, knob["key"], _json_value(str(value)))
        for k, v in (knob.get("also") or {}).items():
            _json_set(d, k, v)
        _write(path, json.dumps(d, indent=3) + nl)
    elif kind == "mo2_mod":
        if str(value) not in ("on", "off"):
            raise SystemExit(f"optimizer: {knob['label']}: a mod is 'on' or 'off', not '{value}'")
        lines, hit = (text or "").splitlines(), False
        for i, line in enumerate(lines):
            if line[1:].strip() == knob["key"] and line[:1] in "+-":
                lines[i] = ("+" if value == "on" else "-") + line[1:]
                hit = True
        if not hit:
            raise SystemExit(f"optimizer: {knob['label']}: no mod named '{knob['key']}' in {path}")
        _write(path, nl.join(lines) + nl)
    elif kind == "toml":
        _write(path, _toml_set(text or "", knob, _split_value(value, len(_keys(knob))), nl))
    elif kind == "env_script":
        _write(path, _env_set(text or "", knob, _split_value(value, len(_keys(knob))), nl, path))
    elif kind == "console_script":
        lines = (text or "").splitlines()
        new, done = [], False
        for line in lines:
            parts = line.strip().split(None, 1)
            if parts and parts[0].lower() == knob["key"].lower():
                if not done:
                    new.append(f"{knob['key']} {value}")
                    done = True
                continue
            new.append(line)
        if not done:
            new.append(f"{knob['key']} {value}")
        _write(path, nl.join(new) + nl)
    return path, None


def _ini_set(text, section, key, value, nl):
    lines = text.splitlines()
    cur, sec_at, out, done = None, None, [], False
    for line in lines:
        s = line.strip()
        if s.startswith("["):
            if sec_at is not None and not done and cur == section:
                out.append(f"{key}={value}")          # the key was not in its section: add it at the section's end
                done = True
            cur = s
            if s == section:
                sec_at = len(out)
        elif not done and (section is None or cur == section) and "=" in s and s.partition("=")[0].strip() == key:
            out.append(line[:line.index("=") + 1] + value)
            done = True
            continue
        out.append(line)
    if not done:
        if section and sec_at is None:
            out += ([""] if out and out[-1].strip() else []) + [section]
        out.append(f"{key}={value}")
    return nl.join(out) + nl


def _json_set(d, dotted, value):
    parts = dotted.split(".")
    for p in parts[:-1]:
        d = d.setdefault(p, {})
    d[parts[-1]] = value


# ---- live ------------------------------------------------------------------------------------------------------
def _base():
    return (os.environ.get("OPTIMIZER_UEVR_BASE") or UEVR_BASE).rstrip("/")


def live_ok(knob):
    """May this setting be changed while the game runs? Only when marked safe live, and never one that rebuilds."""
    return knob.get("live") in LIVE_WAYS and bool(knob.get("live_safe")) and not knob.get("rebuilds")


def push_live(knob, value, exe=None):
    """Send one setting to the running game. (True, what it said) or (False, why not)."""
    if knob.get("live") not in LIVE_WAYS:
        return False, "this setting cannot be changed while the game runs"
    if knob.get("rebuilds"):
        return False, "changing this one live rebuilds part of the picture (a known crash risk): it waits for a start"
    if not knob.get("live_safe"):
        return False, "this setting is not marked safe to change live: it waits for the next start"
    if knob["live"] == "game_bridge":
        ok, said = BR.set_value(exe, knob["key"], value)
        return ok, said
    url = _base() + "/api/console/command"
    body = json.dumps({"command": f"{knob['key']} {value}"}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=C.NET_TIMEOUT_S) as r:
            return 200 <= r.status < 300, r.read(300).decode("utf-8", "replace")
    except OSError as e:
        return False, f"the UEVR connector did not answer ({e})"
