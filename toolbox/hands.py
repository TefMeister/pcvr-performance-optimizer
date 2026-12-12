#!/usr/bin/env python3
"""hands.py - the pretend headset's hands held forward, as if holding a gun (OPT-072, Tefa 2026-12-12: "hands must be
pointing forwards like player is holding the gun and hand out in front of them, without them pointing down. like you
did with the evp app").

With nobody holding controllers, the pretend headset's hands hung straight down. This keeper holds them in the EVP app's
gun hold (the gun low and close in front, a little right of the nose; the other hand by the side; both pointing ahead)
through VR Bench's hand file, and walks and turns them with the pretend head. It is started only by the window's "Start
the game (pretend headset)" button (guided mode: the person at the controls), never in a robot or AI run, whose menu
presses go through the same file. It never presses a button, waits for the game to start, and lets go of the hands and
ends when the game has gone. One per game.

    python toolbox/hands.py <pack>
"""
import ctypes
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from engine import pack as P  # noqa: E402
from engine import settings as C  # noqa: E402

# the EVP app's hold (Lanes' puppet.py, Tefa 2026-12-11: "make this sort of gun holding universal across all games"):
# room metres right, height, forward (minus = in front) against a head at rest, then yaw and pitch in degrees
HOLD = {"right": [0.08, 1.42, -0.27, 0.0, 0.0], "left": [-0.45, 1.00, 0.10, 0.0, 0.0]}
HEAD_AT_REST = (0.0, 1.7, 0.0, 0.0)       # x, y, z, yaw (degrees): where the hold is measured from
TICK_S = 0.05                              # the hands are written this often (they follow the head)
CHECK_S = 1.0                              # is the game still running? asked this often
START_WAIT_S = 300                         # the game has this long to start before the keeper gives up
WOBBLE_M = float(os.environ.get("OPTIMIZER_HANDS_WOBBLE_M") or 0)   # metres; 0 = perfectly still. F-423 (Tefa 2026-12-12:
# "pressing enter didn't register ... instead of a keyboard prompt to continue, i get a gamepad one"): the EVP app's 2 mm
# wobble made REFramework think the controllers were in use and switch the game to gamepad; Visceral calls a hand asleep
# only when it reads 0 0 0, so still hands stay shown


def hold(pack, game_dir):
    """The hold for this pack: its own "hands" over the EVP hold, and a VR mod's own wrist when that mod's file is in
    the game's folder (each mod lays the gun into the hand its own way)."""
    h = {k: list(v) for k, v in HOLD.items()}
    mine = (pack or {}).get("hands") or {}
    for side in ("right", "left"):
        if mine.get(side):
            h[side] = list(mine[side])
    for m in mine.get("mods") or []:
        if game_dir and os.path.isfile(os.path.join(game_dir, m.get("file", ""))):
            for side in ("right", "left"):
                if m.get(side):
                    h[side] = list(m[side])
            break
    return h


def place(hand, head):
    """A hand of the hold, carried along by the head (walked to it and turned with it)."""
    hx, hy, hz, hyaw = head
    a = math.radians(hyaw)
    c, s = math.cos(a), math.sin(a)
    x, y, z = hand[0], hand[1] - HEAD_AT_REST[1], hand[2]
    return [hx + c * x + s * z, hy + y, hz - s * x + c * z, hand[3] + hyaw, hand[4]]


def head_now():
    try:
        with open(os.path.join(C.sim_data_dir(), "runtime_status.json"), encoding="utf-8") as f:
            ht = json.load(f)["head_tracking"]
        p = ht["position"]
        return (float(p["x"]), float(p["y"]), float(p["z"]), math.degrees(float(ht.get("yaw", 0.0))))  # yaw: radians
    except (OSError, ValueError, KeyError, TypeError):
        return HEAD_AT_REST


def _alive(pid):
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, int(pid))         # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    code = ctypes.c_ulong()
    ok = k.GetExitCodeProcess(h, ctypes.byref(code))
    k.CloseHandle(h)
    return bool(ok) and code.value == 259              # STILL_ACTIVE


def run(pack_name):
    from toolbox import game as G
    pack = P.load(pack_name)
    game = pack["name"]
    exe = P.exe_path(pack) or pack["exe"]
    mark = os.path.join(C.game_dir(game), "hands.json")
    try:
        with open(mark, encoding="utf-8") as f:
            other = int(json.load(f).get("pid") or 0)
        if other and other != os.getpid() and _alive(other):
            print(f"the hands are already held for {game} (keeper {other})")
            return 0
    except (OSError, ValueError, TypeError):
        pass
    if os.environ.get("OPTIMIZER_DIR") and not os.environ.get("OPTIMIZER_HANDS_FILE"):
        print("a test folder with no OPTIMIZER_HANDS_FILE: the real VR Bench hand file is not touched")
        return 0
    vb = G.vrbench_dir()
    if not vb:
        print("no VR Bench on this PC: the pretend hands are left as they are")
        return 0
    sys.path.insert(0, vb)
    import vb_input as I
    import vb_settings as S
    path = os.environ.get("OPTIMIZER_HANDS_FILE") or S.INPUT_FILE
    os.makedirs(os.path.dirname(mark), exist_ok=True)
    with open(mark, "w", encoding="utf-8") as f:
        json.dump({"pid": os.getpid(), "since": time.time()}, f)
    G.log(game, "hands: held forward (the EVP gun hold) while the game runs on the pretend headset")
    try:
        t0 = time.time()
        while not C.game_running(exe):
            if time.time() - t0 > START_WAIT_S:
                G.log(game, "hands: the game never started; nothing held")
                return 0
            time.sleep(CHECK_S)
        h = hold(pack, os.path.dirname(exe) if os.path.isabs(exe) else None)
        checked, t0 = time.time(), time.time()
        while True:
            if time.time() - checked > CHECK_S:
                checked = time.time()
                if not C.game_running(exe):
                    break
            hd = head_now()
            w = WOBBLE_M * math.sin((time.time() - t0) * 40.0)
            r, l = place(h["right"], hd), place(h["left"], hd)
            rp = I.pose_from_ypr([r[0] + w, r[1], r[2]], r[3], r[4])
            lp = I.pose_from_ypr([l[0] + w, l[1], l[2]], l[3], l[4])
            inp = I.Input().mode(poses="set", buttons="pass")
            inp.hand(S.HAND_RIGHT, grip=rp, aim=rp)
            inp.hand(S.HAND_LEFT, grip=lp, aim=lp)
            try:
                I.write(inp, path)
            except OSError:
                pass
            time.sleep(TICK_S)
        G.log(game, "hands: the game has gone; the hands are let go")
    finally:
        try:
            I.write(I.Input().mode(poses="pass", buttons="pass"), path)
        except OSError:
            pass
        try:
            os.remove(mark)
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__.strip())
        sys.exit(2)
    sys.exit(run(sys.argv[1]))
