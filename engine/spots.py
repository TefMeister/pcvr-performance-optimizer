"""spots.py - the spots of one game: the places the tour visits and measures (a save slot, a console line, a level jump).

The robot finds them from the game pack (every save slot on this PC, every level the pack lists); the person can add
one, name one, or strike one out. Kept in <OPTIMIZER_DIR>/<game>/spots.json as a list of
  {"id", "label", "by": "robot"|"person", "struck": bool, "gone": bool,
   "reach": {"kind": "save_slot"|"named_save"|"launch_env"|"agent_call"|"console"|"level_jump"|"route", "value": ...}}
  named_save   a save of the pack's library, swapped in with the game closed (engine/saves.py)
  launch_env   a level the game opens by itself when started with these environment values (a developer-menu jump)
  agent_call   a call to the game's connector the AI makes word for word (a console `load <save>`), game running
A robot spot whose save file has vanished is marked "gone" (never measured) and comes back when the file does; the
person's strikes and names are never undone by a new search.
"""
import glob
import json
import os
import re

from engine import settings as C


def _path(game):
    return os.path.join(C.game_dir(game), "spots.json")


def load(game):
    try:
        with open(_path(game), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _save(game, spots):
    os.makedirs(C.game_dir(game), exist_ok=True)
    tmp = _path(game) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(spots, f, indent=1)
    os.replace(tmp, _path(game))


def _fill(value, name):
    """A connector call with {name} filled in, inside every text of it."""
    if isinstance(value, str):
        return value.replace("{name}", name)
    if isinstance(value, dict):
        return {k: _fill(v, name) for k, v in value.items()}
    if isinstance(value, list):
        return [_fill(v, name) for v in value]
    return value


def _found(pack):
    """What the pack says is reachable on this PC now: [(id, label, reach)]."""
    sf = pack.get("spots_find") or {}
    out = []
    if pack.get("named_saves"):
        from engine import saves
        for n in saves.names(pack):
            out.append((f"save:{n}", n, {"kind": "named_save", "value": n}))
    if sf.get("save_glob") and sf.get("reach") == "agent_call":
        for p in sorted(glob.glob(os.path.expandvars(sf["save_glob"]))):
            stem = os.path.splitext(os.path.basename(p))[0]
            out.append((f"save:{stem}", stem, {"kind": "agent_call", "value": _fill(sf["call"], stem)}))
    elif sf.get("save_glob"):
        rx = re.compile(sf.get("slot_re") or r"(\d+)")
        slots = set()
        for p in glob.glob(os.path.expandvars(sf["save_glob"])):
            m = rx.search(os.path.basename(p))
            if m:
                slots.add(int(m.group(1)))
        for n in sorted(slots):
            out.append((f"slot{n}", f"save slot {n} (not named yet)", {"kind": sf.get("reach", "save_slot"), "value": n}))
    for lv in sf.get("levels") or []:
        kind = sf.get("level_reach", "level_jump")
        if kind == "launch_env":
            value = {k: _fill(v, lv.get("value", lv["id"])) for k, v in (lv.get("env") or sf.get("env") or {}).items()}
            for k, v in list(value.items()):
                for key, sub_ in (lv.get("fill") or {}).items():
                    value[k] = value[k].replace("{" + key + "}", sub_)
        else:
            value = lv.get("value", lv["id"])
        out.append((lv["id"], lv.get("label", lv["id"]), {"kind": kind, "value": value}))
    return out


def find(game, pack):
    """Add every spot the pack can reach now that is not on the list yet. Returns how many were added."""
    spots = load(game)
    have = {s["id"]: s for s in spots}
    now = _found(pack)
    now_ids = {sid for sid, _, _ in now}
    added = 0
    for sid, label, reach in now:
        if sid in have:
            have[sid]["gone"] = False
            continue
        spots.append({"id": sid, "label": label, "by": "robot", "struck": False, "gone": False, "reach": reach})
        added += 1
    for s in spots:
        if s["by"] == "robot" and s["id"] not in now_ids:
            s["gone"] = True
    _save(game, spots)
    return added


GUIDED_ENV = "OPTIMIZER_GUIDED"     # set by guided mode: the person picks the place, so only "where you are" counts


def active(game):
    """The spots the tour visits, in list order. In guided mode only the person's own "here" spot (Tefa 2026-12-14:
    "player has to decide where to tune the game and can do it in the intro of the game if they want to")."""
    spots = [s for s in load(game) if not s.get("struck") and not s.get("gone")]
    if os.environ.get(GUIDED_ENV) == "1":
        spots = [s for s in spots if (s.get("reach") or {}).get("kind") == "here"]
    return spots


def get(game, sid):
    for s in load(game):
        if s["id"] == sid:
            return s
    return None


def add(game, label, kind, value):
    spots = load(game)
    n = 1 + sum(1 for s in spots if s["by"] == "person")
    sid = f"p{n}"
    while any(s["id"] == sid for s in spots):
        n += 1
        sid = f"p{n}"
    spots.append({"id": sid, "label": label, "by": "person", "struck": False, "gone": False,
                  "reach": {"kind": kind, "value": value}})
    _save(game, spots)
    return sid


def _change(game, sid, **fields):
    spots = load(game)
    for s in spots:
        if s["id"] == sid:
            s.update(fields)
            _save(game, spots)
            return True
    return False


def strike(game, sid):
    return _change(game, sid, struck=True)


def unstrike(game, sid):
    return _change(game, sid, struck=False)


def name(game, sid, label):
    return _change(game, sid, label=label)
