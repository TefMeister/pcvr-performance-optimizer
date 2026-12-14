"""headsets.py - headset profiles (OPT-037, Tefa 2026-12-12: "optimizing it for a different headset ... can the app
also detect the connected headset and also there be a choice of a button/dropdown list to select different headsets").

Each profile (engine/headsets.json) says the headset's picture size per eye, the refresh rates it offers, how it
connects (streamed or by cable), whether it has eye tracking, what fills in missed frames, and the pretend headset's
own name for it. What a profile changes in a tour:
  - the Target list offers only that headset's rates;
  - on the pretend headset, the OpenXR Simulator is set to that headset (its shape, its full picture size per eye, the
    target rate) for the run, and its settings are put back after (other sessions use the same simulator);
  - the result says which headset it was tuned for, and what the run really saw (the frame meter asks the runtime for
    the headset's name and the per-eye picture it wants; with Virtual Desktop that follows its streaming quality).

detect() finds the connected headset with no game running: Virtual Desktop's own settings name the device it last
streamed to; the active OpenXR runtime is said beside it.
"""
import json
import os
import time

from engine import settings as C

HERE = os.path.dirname(os.path.abspath(__file__))


def profiles():
    with open(os.path.join(HERE, "headsets.json"), encoding="utf-8") as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


def get(pid):
    p = profiles()
    if pid not in p:
        raise SystemExit(f"optimizer: no headset profile '{pid}' (there are: {', '.join(p)})")
    return p[pid]


def match(name):
    """The profile whose names match a device or system name ("Meta Quest 3", "Oculus Quest2"), or None."""
    n = (name or "").lower().replace("-", " ")
    for pid, p in profiles().items():
        if any(m in n or m.replace(" ", "") in n.replace(" ", "") for m in p["match"]):
            return pid
    return None


def _vd_settings():
    return os.environ.get("OPTIMIZER_VD_SETTINGS") or os.path.join(
        os.environ.get("PROGRAMDATA") or r"C:\ProgramData", "Virtual Desktop", "StreamerSettings.json")


def active_runtime():
    """The active OpenXR runtime's file name in plain words (Virtual Desktop, SteamVR, Meta, the simulator), or None."""
    if os.environ.get("OPTIMIZER_RUNTIME") is not None:
        r = os.environ["OPTIMIZER_RUNTIME"]
    else:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Khronos\OpenXR\1") as k:
                r = str(winreg.QueryValueEx(k, "ActiveRuntime")[0])
        except (ImportError, OSError):
            return None
    low = r.lower()
    for word, say in (("virtualdesktop", "Virtual Desktop"), ("virtual desktop", "Virtual Desktop"),
                      ("steamvr", "SteamVR"), ("oculus", "Meta (Oculus / Link)"), ("simulator", "the OpenXR Simulator")):
        if word in low:
            return say
    return os.path.basename(r) or None


def detect():
    """{"id", "label", "how"} for the headset found with no game running, or {"id": None, "how": why not}."""
    runtime = active_runtime()
    try:
        with open(_vd_settings(), encoding="utf-8-sig") as f:
            vd = json.load(f)
    except (OSError, ValueError):
        vd = {}
    name = vd.get("DeviceName")
    pid = match(name) if name else None
    if pid:
        when = (vd.get("LastConnectDate") or "")[:10]
        how = f"your {name} (Virtual Desktop streamed to it" + (f" on {when})" if when else ")")
        if runtime:
            how += f". VR software now: {runtime}"
        return {"id": pid, "label": profiles()[pid]["label"], "how": how}
    why = (f"Virtual Desktop names a {name}, which has no profile yet: pick the nearest one" if name else
           "No headset found yet (Virtual Desktop names one once it has streamed to it): pick yours in the list")
    return {"id": None, "label": None, "how": why + (f". VR software now: {runtime}" if runtime else "")}


def check_target(pid, target):
    p = get(pid)
    if int(target) not in p["rates"]:
        raise SystemExit(f"optimizer: the {p['label']} runs at {', '.join(map(str, p['rates']))} Hz, not {target:g}")


# ---- the pretend headset set to the picked headset for one run ----------------------------------------------------
def _sim_settings():
    return os.path.join(C.sim_data_dir(), "settings.json")


def _sim_backup(game):
    return os.path.join(C.game_dir(game), "sim-settings.backup.json")


def sim_apply(game, pid, target):
    """Set the pretend headset to this headset (its shape, its full picture per eye, the target rate) for the next
    start; the simulator's own settings are kept first, once, and put back by sim_restore. Returns a plain line."""
    p = get(pid)
    path = _sim_settings()
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        cur = json.loads(text)
    except (OSError, ValueError):
        text, cur = None, {}
    os.makedirs(C.game_dir(game), exist_ok=True)
    if not os.path.isfile(_sim_backup(game)):
        with open(_sim_backup(game), "w", encoding="utf-8") as f:
            json.dump({"existed": text is not None, "text": text, "when": time.time()}, f)
    cur.update({"render_width": p["per_eye"][0], "render_height": p["per_eye"][1], "preview_fps": int(target),
                # its head keys only in its own window (Tefa 2026-12-14: "i'm clipping through everything"): with the
                # default it also read W A S D typed into the game, so the head walked through walls with the player
                "input_polling": "preview"})
    if p.get("sim_profile"):
        cur["headset_profile"] = p["sim_profile"]       # one the simulator knows, measured
    cur.update(p.get("sim") or {})                        # a headset it does not know: its view from public specs
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".optimizer-tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cur, f, indent=2)
    os.replace(tmp, path)
    return (f"the pretend headset is a {p['label']} for this run: {p['per_eye'][0]} x {p['per_eye'][1]} per eye at "
            f"{int(target)} a second" + (" (from public specs, not measured)" if p.get("public_specs_only") else ""))


def sim_restore(game):
    """The pretend headset's own settings back as they were before the run. A plain line, or '' (nothing to do)."""
    b = _sim_backup(game)
    if not os.path.isfile(b):
        return ""
    with open(b, encoding="utf-8") as f:
        m = json.load(f)
    path = _sim_settings()
    if m.get("existed"):
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(m["text"])
    elif os.path.isfile(path):
        os.remove(path)
    os.remove(b)
    return "the pretend headset's own settings are back as they were"
