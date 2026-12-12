#!/usr/bin/env python3
"""showcase_obs.py - record a video of a tour for YouTube (Tefa 2026-12-12: before / during / after videos "with a fps
counter clearly visible, also graphics settings displayed on the screen", "the optimizer window gets recorded with the
game video to show off all the work, but none of the desktop").

One OBS scene, built from WINDOWS only (never the screen, so nothing of the desktop can be in it):
  the VR picture   the pretend headset's preview window of the game (Window Capture), filling the picture
  the panel        the text file engine/overlay.py keeps writing (frame rate, slowest frame, settings), top left
  the app          PCVR Performance Optimizer's own window, bottom right (only with --with-app: the "during" video)
  the sound        the game's own sound only (Application Audio Capture)
It works in its own OBS profile and scene collection ("PCVR Optimizer showcase"), so the person's own OBS setup is never
changed. It never switches scenes in an OBS that is already open (a scene collection switch can make OBS close itself
when an add-on holds on to a source: seen 2026-12-12): with OBS open it asks for it to be closed. It starts OBS itself,
and `done` closes it politely and puts OBS's last-used profile and scenes back, so the person's OBS opens as before. 1920 x 1080, 60 frames a second. Needs OBS Studio 30+ (its WebSocket server is switched
on here when it is off, with OBS closed) and the Python package obsws-python.

    python runner/showcase_obs.py start <label> --pack <pack> [--headset quest3] [--target 72] [--with-app] [--out <folder>]
                                                start the panel (frame rate and settings) and the recording; the
                                                game must already be showing in the pretend headset's preview
    python runner/showcase_obs.py stop          stop recording and the panel; prints the file
    python runner/showcase_obs.py done          the person's own OBS profile back; OBS closed if this opened it
"""
import ctypes
import ctypes.wintypes as W
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

PROFILE = COLLECTION = SCENE = "PCVR Optimizer showcase"
SRC_VR, SRC_PANEL, SRC_APP, SRC_SOUND = "VR picture", "Frame rate and settings", "PCVR Performance Optimizer", "Game sound"
WIDTH, HEIGHT, FPS = 1920, 1080, 60
APP_W = 900                                   # the app's window drawn this wide, bottom right
OBS_CFG = os.path.join(os.environ.get("APPDATA", ""), "obs-studio", "plugin_config", "obs-websocket", "config.json")
STATE = os.path.join(os.environ.get("LOCALAPPDATA", ""), "TheOptimizer", "showcase", "obs-state.json")
USER_INI = os.path.join(os.environ.get("APPDATA", ""), "obs-studio", "user.ini")
LAST_KEYS = ("Profile", "ProfileDir", "SceneCollection", "SceneCollectionFile")


def last_used():
    """OBS's last-used profile and scenes ({key: value}) from user.ini, read while OBS is closed."""
    out = {}
    try:
        for line in open(USER_INI, encoding="utf-8-sig"):
            k, sep, v = line.strip().partition("=")
            if sep and k in LAST_KEYS:
                out[k] = v
    except OSError:
        pass
    return out


def put_last_used(values):
    """Write OBS's last-used profile and scenes back (OBS closed), keeping every other line."""
    if not values or not os.path.isfile(USER_INI):
        return
    lines = open(USER_INI, encoding="utf-8-sig").read().splitlines()
    for i, line in enumerate(lines):
        k, sep, _ = line.partition("=")
        if sep and k in values:
            lines[i] = f"{k}={values[k]}"
    open(USER_INI, "w", encoding="utf-8", newline="\r\n").write("\n".join(lines) + "\n")


def obs_exe():
    for p in (os.environ.get("OPTIMIZER_OBS"), r"C:\Program Files\obs-studio\bin\64bit\obs64.exe"):
        if p and os.path.isfile(p):
            return p
    sys.exit("OBS Studio is not installed (obsproject.com; or: winget install OBSProject.OBSStudio)")


def obs_running():
    out = subprocess.run(["tasklist", "/fi", "imagename eq obs64.exe", "/nh"], capture_output=True, text=True).stdout
    return "obs64.exe" in out.lower()


def load_state():
    try:
        return json.load(open(STATE, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(s):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(s, open(STATE, "w", encoding="utf-8"))


def connect(state):
    try:
        import obsws_python as obs
    except ImportError:
        sys.exit("the Python package obsws-python is needed: python -m pip install obsws-python")
    if obs_running() and not state.get("we_started_obs"):
        sys.exit("OBS is open: please close it, then run this again (scenes are never switched in an open OBS)")
    if not obs_running():
        state["last_used"] = last_used()
        cfg = json.load(open(OBS_CFG)) if os.path.isfile(OBS_CFG) else {}
        if not cfg.get("server_enabled"):              # OBS is closed: its WebSocket can be switched on safely
            cfg.update({"server_enabled": True, "server_port": cfg.get("server_port", 4455),
                        "auth_required": False, "first_load": False})
            os.makedirs(os.path.dirname(OBS_CFG), exist_ok=True)
            json.dump(cfg, open(OBS_CFG, "w"))
        exe = obs_exe()
        mine = os.path.isfile(os.path.join(os.path.dirname(USER_INI), "basic", "scenes",
                                           COLLECTION.replace(" ", "_") + ".json"))
        subprocess.Popen([exe, "--minimize-to-tray", "--disable-shutdown-check", "--disable-updater",
                          "--profile", PROFILE, "--collection", COLLECTION if mine else "Untitled"],
                         cwd=os.path.dirname(exe))
        state["we_started_obs"] = True
        time.sleep(5)
    cfg = json.load(open(OBS_CFG))
    last = None
    for _ in range(40):
        try:
            cl = obs.ReqClient(host="localhost", port=cfg.get("server_port", 4455),
                               password=cfg.get("server_password", "") if cfg.get("auth_required", True) else "",
                               timeout=5)
            cl.get_version()                  # 207 "not ready" while OBS is still loading: asked again
            cl.get_profile_list()
            return cl
        except Exception as e:  # noqa: BLE001  (OBS still starting)
            last = e
            time.sleep(1)
    sys.exit(f"could not reach OBS's WebSocket: {last}")


def window_spec(exe, title_has=None, never_has=None):
    """OBS's 'title:class:exe' for the biggest visible window of that program whose title holds title_has."""
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    found = []

    @ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def cb(h, _):
        if not u.IsWindowVisible(h):
            return True
        pid = W.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        hp = k.OpenProcess(0x1000, False, pid.value)
        if not hp:
            return True
        buf, n = ctypes.create_unicode_buffer(1024), W.DWORD(1024)
        ok = k.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(n))
        k.CloseHandle(hp)
        if ok and os.path.basename(buf.value).lower() == os.path.basename(exe).lower():
            t, c, r = ctypes.create_unicode_buffer(256), ctypes.create_unicode_buffer(256), W.RECT()
            u.GetWindowTextW(h, t, 256)
            u.GetClassNameW(h, c, 256)
            u.GetClientRect(h, ctypes.byref(r))
            if (not title_has or title_has in t.value) and not (never_has and never_has in t.value):
                found.append((r.right * r.bottom, t.value, c.value))
        return True
    u.EnumWindows(cb, 0)
    if not found:
        return None
    _, title, cls = max(found)
    esc = lambda s: s.replace(":", "#3A")
    return f"{esc(title)}:{esc(cls)}:{os.path.basename(exe)}"


def rec_encoder():
    """Simple output's encoder by what this PC's OBS offers (its newest log lists them): the graphics card's own first
    (the game loses almost nothing), the processor's x264 last. A fresh profile with no encoder named failed to
    start recording here on 2026-12-12."""
    folder = os.path.join(os.path.dirname(USER_INI), "logs")
    try:
        newest = max((os.path.join(folder, f) for f in os.listdir(folder)), key=os.path.getmtime)
        log = open(newest, encoding="utf-8", errors="replace").read()
    except (OSError, ValueError):
        log = ""
    for mark, name in (("nvenc_h264", "nvenc"), ("h264_texture_amf", "amd"), ("obs_qsv11", "qsv")):
        if mark in log:
            return name
    return "x264"


def setup(cl, state, out_dir):
    cur = cl.get_profile_list()
    if cur.current_profile_name != PROFILE:
        if PROFILE not in cur.profiles:
            cl.create_profile(PROFILE)
        else:
            cl.set_current_profile(PROFILE)
    cols = cl.get_scene_collection_list()
    if cols.current_scene_collection_name != COLLECTION:      # only ever from the "Untitled" OBS was started with
        if COLLECTION not in cols.scene_collections:
            cl.create_scene_collection(COLLECTION)
        else:
            cl.set_current_scene_collection(COLLECTION)
        time.sleep(2)
    os.makedirs(out_dir, exist_ok=True)
    for cat, name, val in [("Output", "Mode", "Simple"), ("SimpleOutput", "RecEncoder", rec_encoder()),
                           ("SimpleOutput", "RecQuality", "Small"),
                           ("SimpleOutput", "RecFormat2", "hybrid_mp4"), ("SimpleOutput", "FilePath", out_dir),
                           ("Output", "FilenameFormatting", "%CCYY-%MM-%DD_%hh-%mm-%ss")]:
        cl.set_profile_parameter(cat, name, val)
    cl.set_video_settings(numerator=FPS, denominator=1, base_width=WIDTH, base_height=HEIGHT, out_width=WIDTH,
                          out_height=HEIGHT)
    if SCENE not in [s["sceneName"] for s in cl.get_scene_list().scenes]:
        cl.create_scene(SCENE)
    cl.set_current_program_scene(SCENE)


def put(cl, name, kind, settings, transform):
    names = [i["inputName"] for i in cl.get_input_list().inputs]
    if name in names:
        cl.set_input_settings(name, settings, True)
    else:
        cl.create_input(SCENE, name, kind, settings, True)
    item = cl.get_scene_item_id(SCENE, name).scene_item_id
    cl.set_scene_item_enabled(SCENE, item, True)
    if transform:
        cl.set_scene_item_transform(SCENE, item, transform)
    return item


def hide(cl, name):
    try:
        cl.set_scene_item_enabled(SCENE, cl.get_scene_item_id(SCENE, name).scene_item_id, False)
    except Exception:  # noqa: BLE001  (not in the scene yet)
        pass


def start_panel(state, pack, label, headset, target, overlay):
    """engine/overlay.py in the background, rewriting the panel twice a second until `stop`"""
    args = [sys.executable, "-m", "engine.cli", "overlay", pack, "--label", label, "--file", overlay]
    if headset:
        args += ["--headset", headset]
    if target:
        args += ["--target", str(target)]
    p = subprocess.Popen(args, cwd=os.path.dirname(HERE), creationflags=0x08000000)    # no console window
    state["panel"] = {"pid": p.pid, "file": overlay}
    for _ in range(20):                       # the first panel is written before OBS reads the file
        if os.path.isfile(overlay):
            return
        time.sleep(0.25)


def stop_panel(state):
    panel = state.pop("panel", None)
    if panel and panel.get("file"):
        open(panel["file"] + ".stop", "w").close()      # the panel's own loop ends at its next tick


def cmd_start(label, exe, with_app, overlay, out_dir, pack=None, headset=None, target=None):
    state = load_state()
    if pack:
        if os.path.exists(overlay):
            os.remove(overlay)
        start_panel(state, pack, label, headset, target, overlay)
    cl = connect(state)
    setup(cl, state, out_dir)
    vr = window_spec(exe, title_has="OpenXR Simulator")
    if not vr:
        sys.exit(f"no pretend-headset preview window of {os.path.basename(exe)}: start the game first")
    fit = {"boundsType": "OBS_BOUNDS_SCALE_INNER", "boundsWidth": WIDTH, "boundsHeight": HEIGHT,
           "positionX": 0, "positionY": 0}
    put(cl, SRC_VR, "window_capture", {"window": vr, "method": 2, "priority": 1, "cursor": False,
                                       "client_area": True}, fit)
    put(cl, SRC_SOUND, "wasapi_process_output_capture", {"window": vr, "priority": 2}, None)
    panel = {"read_from_file": True, "file": overlay, "font": {"face": "Segoe UI", "size": 34, "style": "Bold"},
             "color": 0xFFFFFFFF, "bk_color": 0xFF101018, "bk_opacity": 65, "outline": True, "outline_size": 3,
             "outline_color": 0xFF000000}
    try:
        put(cl, SRC_PANEL, "text_gdiplus_v3", panel, {"positionX": 24, "positionY": 24})   # OBS 30 and later
    except Exception:  # noqa: BLE001
        put(cl, SRC_PANEL, "text_gdiplus_v2", panel, {"positionX": 24, "positionY": 24})
    if with_app:
        app = window_spec("TheOptimizer.exe")
        if not app:
            sys.exit("PCVR Performance Optimizer's window is not open: open it first")
        put(cl, SRC_APP, "window_capture", {"window": app, "method": 2, "priority": 2, "cursor": False,
                                            "client_area": True},
            {"boundsType": "OBS_BOUNDS_SCALE_INNER", "boundsWidth": APP_W, "boundsHeight": HEIGHT // 2,
             "positionX": WIDTH - APP_W - 24, "positionY": HEIGHT - HEIGHT // 2 - 24})
    else:
        hide(cl, SRC_APP)
    cl.start_record()
    for _ in range(10):
        time.sleep(0.5)
        if cl.get_record_status().output_active:
            break
    else:
        save_state(state)
        sys.exit("OBS did not start recording (OBS's own message box says why; its log is in OBS > Help > Log Files)")
    state["recording"] = {"label": label, "since": time.time()}
    save_state(state)
    print(f"recording '{label}': the VR picture, the panel" + (", the app's window" if with_app else "") +
          f"; files go to {out_dir}")
    return 0


def cmd_stop():
    state = load_state()
    cl = connect(state)
    r = cl.stop_record()
    path = getattr(r, "output_path", "")
    rec = state.pop("recording", {}) or {}
    stop_panel(state)
    save_state(state)
    if path and rec.get("label"):
        new = os.path.join(os.path.dirname(path), f"{rec['label']}_{os.path.basename(path)}")
        for _ in range(20):
            try:
                os.replace(path, new)
                path = new
                break
            except OSError:
                time.sleep(0.5)
    print(path or "stopped (OBS gave no file name)")
    return 0


def cmd_done():
    state = load_state()
    if obs_running() and state.get("we_started_obs"):
        subprocess.run(["taskkill", "/im", "obs64.exe"], capture_output=True)       # a polite close
        for _ in range(30):
            if not obs_running():
                break
            time.sleep(1)
    if not obs_running():
        put_last_used(state.get("last_used") or {})
        print("OBS closed; it opens with the person's own profile and scenes next time")
    else:
        print("OBS is still open (it was not closed by this tool): nothing switched")
    save_state({})
    return 0


def _opt(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default


def main(argv):
    if not argv:
        print(__doc__.strip())
        return 2
    if argv[0] == "start" and len(argv) > 1:
        from engine import overlay as OV
        pack = _opt(argv, "--pack")
        exe = _opt(argv, "--exe")
        if pack and not exe:
            from engine import pack as P
            exe = P.load(pack)["exe"]
        if not exe:
            sys.exit("say the game: --pack resident-evil-village")
        out = _opt(argv, "--out", os.path.join(os.path.expanduser("~"), "Videos", "PCVR Performance Optimizer"))
        return cmd_start(argv[1], exe, "--with-app" in argv, _opt(argv, "--overlay", OV.default_file()), out,
                         pack, _opt(argv, "--headset"), _opt(argv, "--target"))
    if argv[0] == "stop":
        return cmd_stop()
    if argv[0] == "done":
        return cmd_done()
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
