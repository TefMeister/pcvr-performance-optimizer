"""saves.py - named saves for a game pack: a library of saves kept under a name ("Village - Church"), and a swap that
puts one of them where the pack's way into play loads it (Tefa 2026-12-10: every unattended run starts from a NAMED
save, never a slot number: slot numbers stop meaning anything once the person plays on).

A pack that has this says, in pack.json:
  "named_saves": {"save_dir": "<glob: the game's save folder, exactly one match>",
                  "slot_file": "<the file the pack's to_play loads, inside that folder>" (or a list of files),
                  "library": "<folder of the named saves>" (default <OPTIMIZER_DIR>/<game>/saves)}
A named save is <library>/<name>/ holding a copy of the slot file(s).

    python -m engine.cli saves keep <game> "<name>" [--from <file in the save folder>]   copy a save into the library
    python -m engine.cli saves list <game>
The toolbox swaps (start) and puts back (end); the person never has to.

The swap, with the game closed: the whole save folder is copied away first and the copy proven by hash; the named
save's file(s) go over the slot file(s); a mark says a swap is in force. end puts every file back from the copy
(removes files the run added, restores changed ones) and proves it by hash, then gives the restored files the time of
now, so a cloud sync (Steam Cloud) sees the person's own files as the newest and never brings the swapped one back.
"""
import glob
import hashlib
import json
import os
import shutil
import time

from engine import settings as C


class SaveError(Exception):
    pass


def _cfg(pack):
    ns = pack.get("named_saves")
    if not ns:
        raise SaveError("this game's pack has no named saves")
    return ns


def library(pack):
    ns = _cfg(pack)
    return os.path.expandvars(ns.get("library") or os.path.join(C.game_dir(pack["name"]), "saves"))


def slot_files(pack):
    f = _cfg(pack)["slot_file"]
    return [f] if isinstance(f, str) else list(f)


def save_dir(pack):
    pat = C.expand(_cfg(pack)["save_dir"], {"exe": ""})
    hits = [d for d in glob.glob(pat) if os.path.isdir(d)]
    if len(hits) != 1:
        raise SaveError(f"expected one save folder for {pat}, found {len(hits)}")
    return hits[0]


def names(pack):
    lib = library(pack) if pack.get("named_saves") else None
    if not lib or not os.path.isdir(lib):
        return []
    return sorted(n for n in os.listdir(lib) if all(os.path.isfile(os.path.join(lib, n, f)) for f in slot_files(pack)))


def keep(pack, name, from_file=None):
    """Copy a save into the library under a name. from_file: which file of the save folder (default: the slot
    file); it is stored as the slot file, so the way into play loads it."""
    if not name.strip() or any(c in name for c in '\\/:*?"<>|'):
        raise SaveError(f"'{name}' cannot be a save's name (no \\ / : * ? \" < > |)")
    d = save_dir(pack)
    files = slot_files(pack)
    srcs = [from_file] if from_file and len(files) == 1 else files
    dest = os.path.join(library(pack), name)
    os.makedirs(dest, exist_ok=True)
    for src, slot in zip(srcs, files):
        p = src if os.path.isabs(src) else os.path.join(d, src)
        if not os.path.isfile(p):
            raise SaveError(f"there is no save file {p}")
        shutil.copy2(p, os.path.join(dest, slot))
    return dest


# ---- the swap ----------------------------------------------------------------------------------------------------
def _keep_dir(pack):
    return os.path.join(C.game_dir(pack["name"]), "save-swap")


def _mark(pack):
    return os.path.join(_keep_dir(pack), "swap.json")


def _sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _hashes(d):
    out = {}
    for base, _, files in os.walk(d):
        for n in files:
            p = os.path.join(base, n)
            out[os.path.relpath(p, d)] = _sha(p)
    return out


def in_force(pack):
    return os.path.isfile(_mark(pack))


def start(pack, name):
    """Put the named save where the way into play loads it. The game must be closed (the caller checks)."""
    if in_force(pack):
        raise SaveError("a save swap is already in force: end it first")
    if name not in names(pack):
        raise SaveError(f"there is no named save '{name}' (there are: {', '.join(names(pack)) or 'none'})")
    d = save_dir(pack)
    copy = os.path.join(_keep_dir(pack), "saves-" + time.strftime("%Y%m%d-%H%M%S"))
    shutil.copytree(d, copy)
    before = _hashes(d)
    if _hashes(copy) != before:
        shutil.rmtree(copy, ignore_errors=True)
        raise SaveError("the copy of the save folder does not match it: nothing changed")
    with open(_mark(pack), "w", encoding="utf-8") as f:
        json.dump({"name": name, "dir": d, "copy": copy, "hashes": before, "when": time.time()}, f)
    for slot in slot_files(pack):
        shutil.copy2(os.path.join(library(pack), name, slot), os.path.join(d, slot))
    return f"the named save '{name}' is in place (every save copied away first)"


def end(pack):
    """Every save back as it was, proven by hash; the restored files get the time of now."""
    if not in_force(pack):
        return "no save swap was in force"
    with open(_mark(pack), encoding="utf-8") as f:
        m = json.load(f)
    d, copy = m["dir"], m["copy"]
    for rel in set(_hashes(d)) - set(m["hashes"]):          # files the run added
        os.remove(os.path.join(d, rel))
    now = time.time()
    for rel, h in m["hashes"].items():
        p = os.path.join(d, rel)
        if not os.path.isfile(p) or _sha(p) != h:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            shutil.copy2(os.path.join(copy, rel), p)
            os.utime(p, (now, now))
    if _hashes(d) != m["hashes"]:
        raise SaveError("the saves could NOT be proven back by hash: the copy is kept at " + copy)
    os.remove(_mark(pack))
    return "every save put back and proven by hash"
