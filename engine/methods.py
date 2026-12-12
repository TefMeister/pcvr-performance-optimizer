"""methods.py - the ways a picture is made, as choices a tour tries (OPT-034, Tefa 2026-12-12: "can we also keep adding
different renderer options or methods the picture is drawn, like what was it GEO11? try steam vr or openxr difference
... some games run better one way than the other").

Two kinds of setting carry a "way":
  method          one choice among several ways the game or its VR mod draws ("methods": {step: {"label", "set": [
                  sub-settings of any file kind, each {kind, file, key, value}], "adds_eye_lag"?, "adds_jitter"?}}):
                  UEVR's rendering methods, a driver's mode. A way that adds eye lag or jitter is never tried.
  launch_choice   a value given to the game's start only ("env": the variable, "values": {step: value}): the OpenXR
                  runtime a game starts through (XR_RUNTIME_JSON). Nothing on the PC is changed: the result says which
                  way was fastest, and the person keeps it (or not) in their own VR software.
The tour tries every way at the tuning spot, one start each, and keeps the fastest that the stepping guard passes
(engine/tour.py, the "methods" phase); the result lists every way with its numbers.

runtimes_for_run(): the OpenXR runtimes a headset run may compare. A Quest reaches the PC through ONE streaming app at a
time, so only runtimes that ride the same connection are offered: the active runtime, and SteamVR when it is
installed (Virtual Desktop and Link both feed it). The pretend headset has one runtime: no runtime choice there.
"""
import glob
import os

from engine import pack as P


def _steamvr_json():
    for lib in P._steam_libraries():
        p = os.path.join(lib, "steamapps", "common", "SteamVR", "steamxr_win64.json")
        if os.path.isfile(p):
            return p
    return None


def _active_json():
    if os.environ.get("OPTIMIZER_ACTIVE_RUNTIME_JSON") is not None:
        return os.environ["OPTIMIZER_ACTIVE_RUNTIME_JSON"] or None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Khronos\OpenXR\1") as k:
            return str(winreg.QueryValueEx(k, "ActiveRuntime")[0])
    except (ImportError, OSError):
        return None


def _name(path):
    low = (path or "").lower()
    for word, say in (("virtualdesktop", "Virtual Desktop's own OpenXR"), ("steamxr", "SteamVR"),
                      ("oculus", "Meta's OpenXR (Link)"), ("simulator", "the OpenXR Simulator")):
        if word in low:
            return say
    return os.path.basename(path or "") or "unknown"


def runtimes_for_run():
    """{step id: (label, runtime json)} for a headset run: the active runtime and SteamVR when found. One or none:
    nothing to compare."""
    out = {}
    act = _active_json()
    if act:
        out["active"] = (_name(act) + " (the PC's active runtime)", act)
    svr = os.environ.get("OPTIMIZER_STEAMVR_JSON") if os.environ.get("OPTIMIZER_STEAMVR_JSON") is not None \
        else _steamvr_json()
    if svr and (not act or os.path.normcase(svr) != os.path.normcase(act)):
        out["steamvr"] = ("SteamVR", svr)
    return out


def runtime_knob():
    """The OpenXR runtime as a launch choice for a headset run, or None when there is nothing to compare."""
    rt = runtimes_for_run()
    if len(rt) < 2:
        return None
    steps = list(rt)
    return {"id": "runtime", "label": "The VR runtime the game starts through", "kind": "launch_choice",
            "env": "XR_RUNTIME_JSON", "steps": steps, "values": {k: v[1] for k, v in rt.items()},
            "map": {k: v[0] for k, v in rt.items()}, "default": 0, "floor": 0, "shows": 0, "cost": 2,
            "restart": True, "keep": None, "method_choice": True}


def is_method(k):
    return k.get("kind") == "method" or k.get("method_choice")


def refused(k, step):
    """Why a way is never tried, or None."""
    m = (k.get("methods") or {}).get(step) or {}
    if m.get("adds_eye_lag"):
        return "it puts the two eyes at different moments (eye lag)"
    if m.get("adds_jitter"):
        return "it makes motion stepped (jitter)"
    return None


def label(k, step):
    m = (k.get("methods") or {}).get(step) or {}
    return m.get("label") or (k.get("map") or {}).get(step) or str(step)
