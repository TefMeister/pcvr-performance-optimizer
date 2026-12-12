"""kinds_test.py - the setting kinds for our own-engine ports (OPT-003): a TOML value (ReXGlue's
draw_resolution_scale_x/y), a switch in a start script's environment (The Darkness's DK_XR_EYE_LIGHT, in .ps1 and
.bat), and a live value through our MCP Game Bridge (a pretend bridge pipe answers here, in the bridge's own protocol).
Each is read, written with its comments and other lines kept, backed up and put back by undo, and checked by the pack
check. Exit 0 = pass."""
import ctypes
import os
import sys
import tempfile
import threading
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
fails = 0

TOML = """# ===== Display =====
fullscreen = false
window_width = 1280
render_target_path_d3d12 = "rtv"   # the fast one
# a comment with draw_resolution_scale_x = 9 in it
draw_resolution_scale_x = 2
draw_resolution_scale_y = 3  # 2026-11-10 sharper

[gpu]
vsync = false
"""

PS1 = """# The Darkness VR on the pretend headset
$env:DK_SBS = "1"
$env:DK_XR_EYE_LIGHT = "0"   # 2026-11-10: the per-eye brightness log off
if (-not $env:DK_DEVMENU_MAIN_CMD) {
    $env:DK_DEVMENU = "1"
}
$p = Start-Process -FilePath (Join-Path $PSScriptRoot "darknessrecomp.exe") -PassThru
"""

BAT = """@echo off
set DK_SBS=1
set "DK_XR_EYE_LIGHT=0"
start "" darknessrecomp.exe
"""


def check(ok, what):
    global fails
    print(("  ok    " if ok else "FAIL: ") + what)
    fails += not ok


class PretendBridge:
    """A named pipe that answers `get` and `set` the way core/bridge.c does: `<id> + name=value`, then `<id> . ok`."""
    def __init__(self, values):
        self.values = dict(values)
        self.name = r"\\.\pipe\optimizer-test-bridge-" + uuid.uuid4().hex[:8]
        self.k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k32.CreateNamedPipeW.restype = ctypes.c_void_p
        self.stop = False
        self.t = threading.Thread(target=self.serve, daemon=True)
        self.t.start()

    def answer(self, line):
        rid, _, rest = line.partition(" ")
        cmd, _, args = rest.partition(" ")
        parts = args.split()
        if cmd == "get" and parts and parts[0] in self.values:
            return f"{rid} + {parts[0]}={self.values[parts[0]]}\n{rid} . ok\n"
        if cmd == "set" and len(parts) == 2 and parts[0] in self.values:
            if parts[1] == "refuse":
                return f"{rid} . err {parts[0]} refused the value {parts[1]}\n"
            self.values[parts[0]] = parts[1]
            return f"{rid} + {parts[0]}={parts[1]}\n{rid} . ok\n"
        return f"{rid} . err no var called {parts[0] if parts else '?'}\n"

    def serve(self):
        k = self.k32
        while not self.stop:
            h = k.CreateNamedPipeW(self.name, 3, 0, 255, 65536, 65536, 0, None)
            if h in (None, ctypes.c_void_p(-1).value):
                return
            h = ctypes.c_void_p(h)
            k.ConnectNamedPipe(h, None)
            buf, data, n = ctypes.create_string_buffer(4096), b"", ctypes.c_ulong(0)
            while b"\n" not in data and k.ReadFile(h, buf, 4096, ctypes.byref(n), None) and n.value:
                data += buf.raw[:n.value]
            if data:
                out = self.answer(data.decode().strip()).encode()
                k.WriteFile(h, out, len(out), ctypes.byref(n), None)
                k.FlushFileBuffers(h)
            k.DisconnectNamedPipe(h)
            k.CloseHandle(h)


def main():
    t = tempfile.mkdtemp(prefix="optimizer-kinds-")
    os.environ["OPTIMIZER_DIR"] = os.path.join(t, "optimizer")
    from engine import knobs as K
    from engine import settings as C
    from engine import pack as P
    game = {"exe": os.path.join(t, "darknessrecomp.exe")}

    # ---- TOML --------------------------------------------------------------------------------------------------
    toml = os.path.join(t, "darknessrecomp.toml")
    open(toml, "w", encoding="utf-8", newline="\n").write(TOML)
    scale = {"id": "draw_scale", "label": "Drawing size", "kind": "toml", "file": toml,
             "keys": ["draw_resolution_scale_x", "draw_resolution_scale_y"], "steps": ["1,1", "2,2", "2,3", "3,3"],
             "floor": 0, "shows": 3, "cost": 3, "keep": toml}
    path_knob = {"id": "rtp", "label": "Render path", "kind": "toml", "file": toml, "key": "render_target_path_d3d12",
                 "steps": ["rov", "rtv"], "shows": 0, "cost": 3, "keep": toml}
    vsync = {"id": "vsync", "label": "Vsync", "kind": "toml", "file": toml, "key": "vsync", "section": "gpu",
             "steps": ["false", "true"], "shows": 0, "cost": 1, "keep": toml}
    check(K.get_value(scale, game) == "2,3", "toml: two keys read as one step '2,3' (not the commented-out line)")
    check(K.step_index(scale, K.get_value(scale, game)) == 2, "toml: '2,3' is the third step")
    check(K.get_value(path_knob, game) == "rtv", "toml: a quoted string is read without its quotes or comment")
    check(K.get_value(vsync, game) == "false", "toml: a key inside a [table]")
    K.set_value(scale, "3,3", game, "darkness")
    K.set_value(path_knob, "rov", game, "darkness")
    K.set_value(vsync, "true", game, "darkness")
    text = open(toml, encoding="utf-8").read()
    check("draw_resolution_scale_x = 3\n" in text and "draw_resolution_scale_y = 3  # 2026-11-10 sharper" in text,
          "toml: both keys written, the comment after the value kept")
    check('render_target_path_d3d12 = "rov"   # the fast one' in text, "toml: a string stays quoted, its comment kept")
    check("[gpu]\nvsync = true" in text and "# a comment with draw_resolution_scale_x = 9 in it" in text,
          "toml: the table's key changed; comment lines untouched")
    check(text.count("\n") == TOML.count("\n"), "toml: no line added or lost")
    new = dict(path_knob, key="resolution_scale", steps=["1", "2"])
    K.set_value(new, "2", game, "darkness")
    text = open(toml, encoding="utf-8").read()
    check(text.index("resolution_scale = 2") < text.index("[gpu]"), "toml: a missing top-level key goes before the first table")
    try:
        K.set_value(scale, "2", game, "darkness")
        check(False, "toml: a step with one value for two keys is refused")
    except SystemExit:
        check(True, "toml: a step with one value for two keys is refused")

    # ---- env_script (.ps1 and .bat) ------------------------------------------------------------------------------
    ps1 = os.path.join(t, "dk_vr_sim_hands.ps1")
    open(ps1, "w", encoding="utf-8", newline="\r\n").write(PS1)
    eye = {"id": "eye_light", "label": "Per-eye brightness log", "kind": "env_script", "file": ps1,
           "key": "DK_XR_EYE_LIGHT", "steps": ["0", "1"], "shows": 0, "cost": 2, "keep": ps1}
    menu = dict(eye, id="menu", key="DK_DEVMENU")
    check(K.get_value(eye, game) == "0", "env_script: the switch read from the .ps1")
    check(K.get_value(menu, game) == "1", "env_script: a switch set only inside an if is still found")
    K.set_value(eye, "1", game, "darkness")
    raw = open(ps1, "rb").read().decode()
    check('$env:DK_XR_EYE_LIGHT = "1"   # 2026-11-10: the per-eye brightness log off\r\n' in raw,
          "env_script: value changed, comment and Windows line ends kept")
    lod = dict(eye, id="lod", key="DK_LOD_BIAS", steps=["0", "1", "2"])
    K.set_value(lod, "2", game, "darkness")
    lines = open(ps1, encoding="utf-8").read().splitlines()
    at = next(i for i, l in enumerate(lines) if "DK_LOD_BIAS" in l)
    check(lines[at + 1].startswith("$p = Start-Process"), "env_script: a missing switch is added just before the game starts")
    check(K.get_value(lod, game) == "2", "env_script: the added switch reads back")
    bat = os.path.join(t, "start.bat")
    open(bat, "w", encoding="utf-8").write(BAT)
    beye = dict(eye, file=bat, keep=bat)
    check(K.get_value(beye, game) == "0", "env_script: set \"KEY=value\" read from a .bat")
    K.set_value(beye, "1", game, "darkness")
    check('set "DK_XR_EYE_LIGHT=1"' in open(bat, encoding="utf-8").read(), "env_script: a .bat's quoted set changed")
    two = dict(beye, id="two", keys=["DK_SBS", "DK_XR_EYE_LIGHT"], steps=["0,0", "1,1"])
    check(K.get_value(two, game) == "1,1", "env_script: two switches as one step")

    # ---- undo puts every file back ------------------------------------------------------------------------------
    out = K.restore_all("darkness")
    check(open(toml, encoding="utf-8").read() == TOML and open(ps1, "rb").read().decode() == PS1.replace("\n", "\r\n")
          and open(bat, encoding="utf-8").read() == BAT and len(out) == 3,
          "undo: the TOML, the .ps1 and the .bat put back exactly")

    # ---- the Game Bridge (a pretend pipe in the bridge's protocol) ----------------------------------------------
    br = PretendBridge({"view.fov": "108", "dk.eye_light": "0"})
    os.environ["OPTIMIZER_BRIDGE_PIPE"] = br.name
    fov = {"id": "fov", "label": "View width", "kind": "bridge_value", "key": "view.fov", "live": "game_bridge",
           "live_safe": True, "steps": ["96", "108"], "shows": 2, "cost": 1, "keep": None}
    check(K.live_value(fov, game["exe"]) == "108", "bridge: the live value read through the pipe")
    check(K.live_ok(fov), "bridge: a value marked safe live may change live")
    ok, said = K.push_live(fov, "96", game["exe"])
    check(ok and br.values["view.fov"] == "96", "bridge: a live change reaches the game")
    ok, said = K.push_live(dict(fov), "refuse", game["exe"])
    check(not ok and "refused" in said, "bridge: a value the game refuses is said, not taken")
    check(K.start_value(fov, game) == ("96", "live"), "bridge: start values come from the running game first")
    check(not K.live_ok(dict(fov, live_safe=False)), "bridge: not marked safe live = not changed live")
    os.environ["OPTIMIZER_BRIDGE_PIPE"] = r"\\.\pipe\optimizer-nothing-" + uuid.uuid4().hex[:6]
    check(K.live_value(fov, game["exe"]) is None, "bridge: no bridge listening = no value, no error")
    ok, said = K.push_live(fov, "96", game["exe"])
    check(not ok and "did not answer" in said, "bridge: no bridge listening = said in plain words")
    # a live value kept as a start-script switch: read from there while the game is closed
    kept = dict(fov, id="eye_bridge", key="dk.eye_light", steps=["0", "1"],
                keep={"kind": "env_script", "file": ps1, "key": "DK_XR_EYE_LIGHT"})
    check(K.start_value(kept, game) == ("0", "file"), "bridge: a closed game's value read from its lasting home")
    k2 = K.kept(kept)
    check(k2["kind"] == "env_script" and k2["key"] == "DK_XR_EYE_LIGHT", "bridge: its lasting home as a setting")
    br.stop = True

    # ---- the checks ---------------------------------------------------------------------------------------------
    check("toml" in C.KINDS and "env_script" in C.KINDS and "bridge_value" in C.KINDS, "the three kinds are known")
    probs = C.check_profile({"knobs": [dict(scale, steps=["1", "2"])]})
    check(any("one value per key" in p for p in probs), "check: every step needs one value per key")
    probs = C.check_profile({"knobs": [dict(fov, live="uevr_http")]})
    check(any("Game Bridge" in p for p in probs), "check: a bridge value must go through the Game Bridge")
    probs = C.check_profile({"knobs": [dict(eye, keys=["A", "B"], kind="ini", steps=["0,0", "1,1"])]})
    check(any("only for toml and env_script" in p for p in probs), "check: several keys only for toml/env_script")
    pk = {"settings": {"knobs": [dict(fov, keep=ps1)]}}
    check(any("needs its kind" in p for p in P.check(pk)), "pack check: a bridge value kept in a file must say its kind")
    pk = {"settings": {"knobs": [dict(fov, keep={"kind": "live_cvar", "file": ps1})]}}
    check(any("kind of setting with a file" in p for p in P.check(pk)), "pack check: keep's kind must have a file")
    pk = {"settings": {"knobs": [dict(fov, live_safe=False)]}}
    check(any("not marked safe" in p for p in P.check(pk)), "pack check: a live-only bridge value must be safe live")

    print("kinds_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
