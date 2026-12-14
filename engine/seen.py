"""seen.py - what the running game really uses, read by a small reader the Optimizer puts into the game for a tour.

Tefa 2026-12-14: "sometimes when files are changed, in game settings still show what was there before". A file can say
one thing while the game draws with another: in Village the VR mod switches anti-aliasing (TAA) and volumetric lighting
off while the game runs, whatever config.ini and the menu say. So after every start the Optimizer checks each setting
it changed against the game's own value, and a setting the game did not take is put back and never tuned again.

The same reader says whether the person is in play (a player in the world) or on the title screen / main menu, so
DONE is refused before play starts (F-420: DONE was taken at the title screen in Tefa's first guided run).

A pack's "seen" block:
  {"reader": "<a file inside the pack>",            e.g. "optimizer_live.lua"
   "install_to": "{exe_dir}\\\\...\\\\<file>",         where the game loads it (REFramework's autorun folder)
   "file": "{exe_dir}\\\\...\\\\live.json"}             what it writes: {"t", "n", "in_play", "render": {...}}
and a knob's "seen": {"key": "<name in render>", "as": {"<step>": ["<values that mean that step>", ...]}}
(no "as" entry for a step = the step itself is the only value that matches).
The reader goes in with a backup first (so Undo takes it out too) and comes out again when the tour ends.
"""
import json
import os
import shutil
import time

from engine import knobs as K
from engine import pack as P
from engine import settings as C

FRESH_S = 10.0           # a reading older than this is from a game that has gone (the reader writes every 2 s)


def _block(pack):
    return pack.get("seen") or None


def _path(pack, exe, field):
    b = _block(pack)
    if not b or not b.get(field) or not exe:
        return None
    return C.expand(b[field], {"exe": exe})


def install(pack, exe, game):
    """Put the reader into the game (backed up first: Undo removes it). Returns a plain line, or None (no reader)."""
    b = _block(pack)
    to = _path(pack, exe, "install_to")
    if not b or not to:
        return None
    src = os.path.join(P.pack_dir(pack["name"]), b["reader"])
    if not os.path.isfile(src):
        return f"the game's reader {b['reader']} is missing from the pack: changes are not checked in the game"
    os.makedirs(os.path.dirname(to), exist_ok=True)
    K.backup_once(game, to)
    shutil.copyfile(src, to)
    return "the reader that checks what the game really uses is in place"


def remove(pack, exe):
    """Take the reader out again (the tour has ended). Its last reading is left where it is."""
    to = _path(pack, exe, "install_to")
    if to and os.path.isfile(to):
        try:
            os.remove(to)
            return "the reader is taken out of the game again"
        except OSError:
            return "the reader could not be taken out (the game still has it open): it only reads, it is harmless"
    return None


def read(pack, exe):
    """The reader's newest reading, or None (no reader, not written yet, or older than FRESH_S)."""
    path = _path(pack, exe, "file")
    if not path or not os.path.isfile(path):
        return None
    if time.time() - os.path.getmtime(path) > FRESH_S:
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def in_play(pack, exe):
    """True in play, False on the title screen or a main menu, None when the game has no reader (not known)."""
    if not _block(pack):
        return None
    d = read(pack, exe)
    if d is None:
        return False          # a pack with a reader and no fresh reading: the game is not far enough in yet
    return bool(d.get("in_play"))


def matches(knob, step, value):
    want = (knob.get("seen") or {}).get("as", {}).get(str(step))
    if want is None:
        want = [step]
    return str(value).lower() in [str(w).lower() for w in want]


def mismatches(pack, exe, knobs, levels):
    """[(knob, wanted step, the game's value)] for every checked knob whose game value is not the step it is set to.
    Empty when nothing is checked or there is no fresh reading."""
    d = read(pack, exe)
    if not d:
        return []
    render = d.get("render") or {}
    out = []
    for k in knobs:
        key = (k.get("seen") or {}).get("key")
        i = levels.get(k["id"])
        if not key or i is None or key not in render:
            continue
        step = k["steps"][i]
        if not matches(k, step, render[key]):
            out.append((k, step, render[key]))
    return out
