"""overlay.py - a live text panel for videos (Tefa 2026-12-12: "record a video with a fps counter clearly visible, also
graphics settings displayed on the screen while recording for a youtube video for Before and After videos").

Twice a second it rewrites one small text file: the game, which video it is (BEFORE / TUNING / AFTER), the frame rate
from the frame meter (the last two seconds: frames a second, the slowest frame, late frames), the target, the headset,
and every setting of the game's pack with its value now (from a running tour when there is one, else from the files).
OBS shows the file as a text source (tools/showcase_obs.py); nothing else of the PC is in it.

    python -m engine.cli overlay <pack> [--label BEFORE] [--file <path>] [--seconds N]
"""
import json
import os
import time

from engine import knobs as K
from engine import pack as P
from engine import read as R
from engine import settings as C

EVERY_S = 0.5


def default_file():
    return os.path.join(C.base_dir(), "showcase", "overlay.txt")


def settings_lines(pack, exe):
    tour = None
    try:
        with open(os.path.join(C.game_dir(pack["name"]), "tour.json"), encoding="utf-8") as f:
            tour = json.load(f)
    except (OSError, ValueError):
        pass
    out = []
    running_tour = tour and tour.get("phase") not in ("done", "stopped", "undone")
    for k in (pack.get("settings") or {}).get("knobs") or []:
        val = None
        if running_tour and k["id"] in (tour.get("levels") or {}):
            val = k["steps"][tour["levels"][k["id"]]]
        if val is None:
            val, _ = K.start_value(k, {"exe": exe})
        name = (k.get("map") or {}).get(str(val)) if val is not None else None
        out.append(f"{k['label']}: {name or (val if val is not None else 'unknown')}")
    for s in pack.get("shown") or []:            # read only: the game's own settings, never changed by the app
        val = K.get_value(dict(s, kind=s.get("kind", "ini")), {"exe": exe})
        if val is not None:
            out.append(f"{s['label']}: {(s.get('map') or {}).get(str(val), val)}")
    return out


def text(pack, label, headset_label=None, target=None):
    exe = P.exe_path(pack) or pack["exe"]
    live = R.read_live(os.path.splitext(os.path.basename(exe))[0]) or {}
    fresh = live and live.get("_age_s", 99) < 3
    lines = [f"PCVR Performance Optimizer  |  {pack.get('label', pack['name'])}", f"{label}", ""]
    if fresh and live.get("fps"):
        late = live.get("missed", 0)
        lines.append(f"FPS {live['fps']:.0f}   slowest frame {live.get('worst_ms', 0):.1f} ms   late frames (2 s): {late}")
    else:
        lines.append("FPS  -- (the game is not drawing to the headset yet)")
    if target:
        lines.append(f"target {target:g} frames a second")
    if headset_label:
        lines.append(f"headset: {headset_label}")
    seen = fresh and live.get("view_w") and f"{live['view_w']} x {live['view_h']} per eye"
    if seen:
        lines.append(f"picture asked for: {seen}")
    lines += ["", "Settings now:"] + ["  " + s for s in settings_lines(pack, exe)]
    return "\n".join(lines) + "\n"


def run(pack_name, label="", path=None, seconds=None, headset_label=None, target=None):
    pack = P.load(pack_name)
    path = path or default_file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    stop = path + ".stop"
    if os.path.exists(stop):
        os.remove(stop)
    t0 = time.time()
    while not os.path.exists(stop) and (seconds is None or time.time() - t0 < seconds):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text(pack, label, headset_label, target))
        try:
            os.replace(tmp, path)
        except PermissionError:          # OBS is reading the file this moment: the next tick writes it
            pass
        time.sleep(EVERY_S)
    return path
