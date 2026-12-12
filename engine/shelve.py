"""shelve.py - every tour shelved for Gold Digger (OPT-009), so what each setting costs is learned across games.

At a tour's end (done or stopped) PCVR Performance Optimizer writes a TOUR CARD: <OPTIMIZER_DIR>/<game>/tours/<stamp>/ holding
  tour.json     the whole tour (every spot, measure, change and verdict)
  result.txt    what the person read
  costs.tsv     one line per change: game, engine kind, setting, from, to, the frame rate and slowest 1% and pacing
                before and after, ms a frame it cost or saved, and what became of it: the cross-game table
  spots.json    the spots and how each is reached
  markers.tsv   the spot markers beside the frame meter's recording (when, which spot, which settings)
When Lanes is on this PC its Gold Digger gets the card on the shelf "optimizer" (`gd.py add <project> <card>
--shelf optimizer`), under the game's Lanes project name; /lanes:gd reads it with the rest of that game's runs.
Without Lanes the card simply stays where it is, and the result says so. Shelved once per tour.
"""
import glob
import json
import os
import shutil
import subprocess
import sys

from engine import settings as C

SHELF = "optimizer"
COST_HEAD = ["game", "engine", "setting", "label", "dir", "from", "to", "spot", "fps_before", "fps_after",
             "low1_before", "low1_after", "uneven_before", "uneven_after", "ms", "result"]


def _gd():
    if os.environ.get("OPTIMIZER_GD") is not None:
        return os.environ["OPTIMIZER_GD"] or None
    home = os.path.expanduser("~")
    cands = [os.path.join(home, "github-backups", "_lanes-next-wt", "plugins", "lanes", "tools", "gd.py")]
    cands += sorted(glob.glob(os.path.join(home, ".claude", "plugins", "cache", "lanes-plugin", "lanes", "*", "tools",
                                           "gd.py")), reverse=True)
    return next((c for c in cands if os.path.isfile(c)), None)


def cost_rows(tour):
    knobs = {k["id"]: k for k in tour["knobs"]}
    out = []
    for c in tour.get("changes") or []:
        if not c.get("knob") or c.get("dir") not in ("raise", "lower", "survey"):
            continue
        k = knobs.get(c["knob"], {})
        b, a = c.get("before") or {}, c.get("after") or {}
        ms = ""
        if b.get("fps") and a.get("fps"):
            ms = round(1000.0 / b["fps"] - 1000.0 / a["fps"], 2)
        out.append([tour["game"], k.get("engine") or tour.get("engine") or "", c["knob"], k.get("label", ""), c["dir"],
                    str(k.get("steps", [None] * 99)[c["from"]] if c.get("from") is not None else ""),
                    str(k.get("steps", [None] * 99)[c["to"]] if c.get("to") is not None else ""), c.get("spot", ""),
                    b.get("fps", ""), a.get("fps", ""), b.get("low1_fps", ""), a.get("low1_fps", ""),
                    b.get("uneven_pct", ""), a.get("uneven_pct", ""), ms, str(c.get("result", ""))])
    for kid, spots in ((tour.get("survey") or {}).get("results") or {}).items():
        k = knobs.get(kid, {})
        for sid, r in spots.items():
            w, wo = r.get("with") or {}, r.get("without") or {}
            ms = round(1000.0 / w["fps"] - 1000.0 / wo["fps"], 2) if w.get("fps") and wo.get("fps") else ""
            out.append([tour["game"], k.get("engine") or tour.get("engine") or "", kid, k.get("label", ""), "without",
                        "on", "off", sid, w.get("fps", ""), wo.get("fps", ""), w.get("low1_fps", ""),
                        wo.get("low1_fps", ""), w.get("uneven_pct", ""), wo.get("uneven_pct", ""), ms,
                        r.get("not_measured") or "measured, put back"])
    return out


def card(game, tour):
    """Write the tour card; returns its folder."""
    d = os.path.join(C.game_dir(game), "tours", tour.get("stamp") or "tour")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "tour.json"), "w", encoding="utf-8") as f:
        json.dump(tour, f, indent=1)
    for name in ("result.txt", "spots.json"):
        src = os.path.join(C.game_dir(game), name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(d, name))
    with open(os.path.join(d, "costs.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(COST_HEAD) + "\n")
        for r in cost_rows(tour):
            f.write("\t".join(str(x) for x in r) + "\n")
    snaps = os.path.join(C.game_dir(game), "snapshots", tour.get("stamp") or "tour")
    if os.path.isdir(snaps):                     # OPT-050: the key points' pictures go with the card
        dst = os.path.join(d, "snapshots")
        os.makedirs(dst, exist_ok=True)
        for n in os.listdir(snaps):
            shutil.copy2(os.path.join(snaps, n), os.path.join(dst, n))
    mk = os.path.join(C.meter_dir(), f"{tour.get('stamp')}_{tour.get('exe_stem')}.frametime-spots.tsv")
    if os.path.isfile(mk):
        shutil.copy2(mk, os.path.join(d, "markers.tsv"))
    return d


def shelve(game, tour):
    """The card, and (with Lanes) Gold Digger's shelf. One line for the result."""
    d = card(game, tour)
    gd = _gd()
    project = tour.get("lanes_prefix")
    if project == "pretend-vr":                  # the tests' and the dry run's pretend game is never shelved
        return f"the tour's card is kept at {d} (the pretend game is never shelved)"
    if not gd or not project:
        return f"the tour's card is kept at {d} (Gold Digger is Lanes'; without it nothing is shelved)"
    try:
        r = subprocess.run([sys.executable, gd, "add", project, d, "--shelf", SHELF], capture_output=True, text=True,
                           timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        return f"the tour's card is kept at {d}; Gold Digger did not take it ({e})"
    if r.returncode != 0:
        said = (r.stdout + r.stderr).strip().splitlines()[-1:] or ["no words"]
        return f"the tour's card is kept at {d}; Gold Digger did not take it ({said[0]})"
    return f"shelved for Gold Digger: {project}, shelf '{SHELF}' (and kept at {d})"
