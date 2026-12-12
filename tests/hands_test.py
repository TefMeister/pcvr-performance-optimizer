"""hands_test.py - the pretend headset's hands held forward as if holding a gun (OPT-072, Tefa 2026-12-12: "hands
must be pointing forwards like player is holding the gun and hand out in front of them, without them pointing down.
like you did with the evp app"): the EVP app's hold (the gun low and close in front, the other hand by the side, both
pointing ahead); a pack may give its own wrist, also per VR mod; the hands walk and turn with the pretend head; the
keeper writes VR Bench's hand file while the game runs, lets go when the game has gone, and only one runs per game.
No real VR Bench file is touched (OPTIMIZER_HANDS_FILE). Exit 0 = pass."""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
fails = 0


def check(ok, what):
    global fails
    print(("  ok    " if ok else "FAIL: ") + what)
    fails += not ok


def near(a, b, tol=1e-3):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def wait_for(fn, seconds):
    t0 = time.time()
    while time.time() - t0 < seconds:
        v = fn()
        if v:
            return v
        time.sleep(0.1)
    return fn()


def main():
    import dry_run
    from toolbox import hands as H
    t = tempfile.mkdtemp(prefix="optimizer-hands-")
    try:
        h = H.hold({}, None)
        check(near(h["right"], [0.08, 1.42, -0.27, 0, 0]) and near(h["left"], [-0.45, 1.00, 0.10, 0, 0]),
              "no word from the pack: the EVP app's hold, both hands pointing ahead (no pitch down)")
        game_dir = os.path.join(t, "game")
        pack = {"hands": {"right": [0.08, 1.42, -0.27, 5, 10],
                          "mods": [{"file": "plugins/visceral_re8.dll", "right": [0.08, 1.42, -0.27, 21, 69]}]}}
        check(near(H.hold(pack, game_dir)["right"], [0.08, 1.42, -0.27, 5, 10]), "a pack's own wrist")
        os.makedirs(os.path.join(game_dir, "plugins"))
        open(os.path.join(game_dir, "plugins", "visceral_re8.dll"), "wb").close()
        check(near(H.hold(pack, game_dir)["right"], [0.08, 1.42, -0.27, 21, 69]),
              "a VR mod found in the game's folder: that mod's wrist")

        check(H.WOBBLE_M == 0, "the hands are held perfectly still (F-423: a wobble made REFramework switch the game to "
              "gamepad, so Enter did not always register)")
        r = H.place([0.08, 1.42, -0.27, 0, 0], (0.0, 1.7, 0.0, 0.0))
        check(near(r, [0.08, 1.42, -0.27, 0, 0]), "the head at rest: the hand where the hold says")
        r = H.place([0.08, 1.42, -0.27, 0, 0], (1.0, 1.7, 2.0, 90.0))
        d = math.hypot(r[0] - 1.0, r[2] - 2.0)
        check(abs(d - math.hypot(0.08, 0.27)) < 1e-6 and abs(r[3] - 90.0) < 1e-6 and r[1] == 1.42,
              f"the head walked and turned: the hand comes along, turned with it ({[round(v, 3) for v in r]})")
        check(r[0] < 1.0, "turned 90 degrees left, 'in front' is to the left (minus x)")

        env, _ = dry_run.prepare(t)
        hand_file = os.path.join(t, "vb", "input.json")
        head_file = os.path.join(t, "sim", "runtime_status.json")
        os.makedirs(os.path.dirname(head_file))
        with open(head_file, "w", encoding="utf-8") as f:
            json.dump({"head_tracking": {"position": {"x": 0.0, "y": 1.7, "z": 0.0}, "yaw": 0.0}}, f)
        env.update({"OPTIMIZER_HANDS_FILE": hand_file, "OPTIMIZER_SIM_STATUS": head_file})
        running = env["OPTIMIZER_RUNNING_FILE"]
        open(running, "w").close()                       # the pretend game "runs"
        p = subprocess.Popen([sys.executable, os.path.join(ROOT, "toolbox", "hands.py"), "pretend"], env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        got = wait_for(lambda: (read(hand_file) or {}).get("mode", {}).get("poses") == "set" and read(hand_file), 10)
        vr = (got or {}).get("vr") or {}
        rp = ((vr.get("right") or {}).get("grip_pose") or {}).get("p") or [9, 9, 9]
        check(bool(got) and abs(rp[1] - 1.42) < 0.01 and abs(rp[2] + 0.27) < 0.01 and (vr.get("left") or {}).get("aim_pose"),
              f"while the game runs, both hands are held (right at {rp})")
        check((got or {}).get("mode", {}).get("buttons") == "pass", "it never presses a button (buttons pass through)")
        p2 = subprocess.run([sys.executable, os.path.join(ROOT, "toolbox", "hands.py"), "pretend"], env=env,
                            capture_output=True, text=True, timeout=30)
        check(p2.returncode == 0 and "already" in p2.stdout, f"a second keeper for the same game ends at once ({p2.stdout.strip()[:100]})")
        os.remove(running)                               # the game has gone
        ended = wait_for(lambda: p.poll() is not None, 10)
        last = read(hand_file) or {}
        check(ended and last.get("mode", {}).get("poses") == "pass",
              f"the game gone: the keeper lets go of the hands and ends ({last.get('mode')})")
        check(not os.path.exists(os.path.join(env["OPTIMIZER_DIR"], "pretend", "hands.json")), "its marker is gone")
        if p.poll() is None:
            p.kill()

        # F-422 (Tefa 2026-12-12, 0.1.23: "blck window keeppoppng up"): the keeper was started with no console at all,
        # so each once-a-second tasklist check opened a console window of its own. Started hidden instead, and the
        # check itself never shows a window.
        import subprocess as sp
        seen = {}
        real_popen, real_run = sp.Popen, sp.run

        class FakePopen:
            def __init__(self, cmd, **kw):
                seen["popen"] = kw.get("creationflags", 0)
        sp.Popen = FakePopen
        try:
            from runner import guided as GU

            class Box:
                pack = {"name": "resident-evil-village", "launch": {"vrbench": True}}
            os.environ.pop("OPTIMIZER_FAKE_VRBENCH", None)
            GU.start_hands(Box())
        finally:
            sp.Popen = real_popen
        if os.name == "nt":
            f = seen.get("popen", 0)
            check(f & 0x08000000 and not f & 0x00000008,
                  f"the hands keeper starts hidden (CREATE_NO_WINDOW), not console-less (flags {f:#x})")

        def fake_run(cmd, **kw):
            seen["run"] = kw.get("creationflags", 0)
            return real_run(["cmd", "/c", "echo"], capture_output=True, text=True)
        sp.run = fake_run
        try:
            from engine import settings as C
            for k in ("OPTIMIZER_FAKE_RUNNING", "OPTIMIZER_RUNNING_FILE"):
                os.environ.pop(k, None)
            C.game_running("re8.exe")
        finally:
            sp.run = real_run
        if os.name == "nt":
            check(seen.get("run", 0) & 0x08000000, "the is-the-game-running check never opens a window")
    finally:
        shutil.rmtree(t, ignore_errors=True)
    print("hands_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
