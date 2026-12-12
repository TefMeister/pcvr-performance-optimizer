"""guard_test.py - the stepping guard (OPT-008): a setting marked as adding eye lag or jitter is never a lever; a change
that makes the frame pacing uneven is refused and put back even when it is faster; the result says both. Made-up
meter rows, the tour machine driven directly. Exit 0 = pass."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
fails = 0
T = tempfile.mkdtemp(prefix="optimizer-guard-")
os.environ["OPTIMIZER_DIR"] = os.path.join(T, "optimizer")
os.environ["OPTIMIZER_NO_GPU"] = "1"
os.environ["OPTIMIZER_NO_BEGONE"] = "1"
os.environ["OPTIMIZER_UEVR_BASE"] = "http://127.0.0.1:9"
os.environ["OPTIMIZER_FAKE_RUNNING"] = "0"


def check(ok, what):
    global fails
    print(("  ok    " if ok else "FAIL: ") + what)
    fails += not ok


def rows(fps, uneven=False, n=900):
    """Frames at fps; uneven: every other frame alternates short / long (same average), i.e. stepped motion."""
    iv, t, out = 1000.0 / fps, 0.0, []
    for i in range(n):
        x = iv * (0.6 if i % 2 else 1.4) if uneven else iv
        t += x
        out.append({"t_ms": t, "interval_ms": x, "period_ms": 1000.0 / 72, "work_ms": iv * 0.5})
    return out


def main():
    from engine import read as R
    from engine import tour as TR
    from engine import finish as F
    from engine import guard as GD
    even, steps = R.summarize(rows(80), 72), R.summarize(rows(80, uneven=True), 72)
    check(even["uneven_pct"] == 0 and steps["uneven_pct"] > 90, "pacing: even frames 0% uneven, alternating ~100%")
    check(abs(even["fps"] - steps["fps"]) < 0.5, "pacing: the same average frame rate either way (fps alone misses it)")
    check(GD.never_lever({"adds_eye_lag": True}) and GD.never_lever({"adds_jitter": True}) and not GD.never_lever({}),
          "never_lever: eye lag and jitter settings are never levers")

    ini = os.path.join(T, "game.ini")
    open(ini, "w").write("AFR=0\nShadows=1\n")
    knobs = [{"id": "afr", "label": "Alternate eye rendering", "kind": "ini", "file": ini, "key": "AFR",
              "steps": ["1", "0"], "default": 1, "floor": 0, "shows": 0, "cost": 3, "restart": True,
              "adds_eye_lag": True, "keep": ini},
             {"id": "shadows", "label": "Shadows", "kind": "ini", "file": ini, "key": "Shadows",
              "steps": ["0", "1", "2"], "default": 1, "floor": 0, "shows": 2, "cost": 2, "restart": True, "keep": ini}]
    pack = {"name": "g", "exe": "g.exe", "settings": {"knobs": knobs}, "godmode": None, "settle": 0,
            "spots_find": {"levels": [{"id": "busy"}], "level_reach": "console"}}
    TR.begin("g", pack, build="b1")
    # holding with room at 90: the tour raises shadows to 2, which runs 95 a second but stepped -> refused
    for _ in range(200):
        st = TR.next_step("g")
        if st["do"] == "reach":
            TR.arrived("g")
        elif st["do"] == "settle_wait":
            TR.settled("g")
        elif st["do"] == "look_and_measure":
            lv = TR.load("g")["levels"]
            TR.measured("g", rows(95, uneven=True) if lv["shadows"] == 2 else rows(90), {"load_avg": 60})
        elif st["do"] == "set":
            TR.changed("g", st["knob"], st["to"])
        elif st["do"] == "connector_cost":
            TR.cost("g", 1.0, 1.0)
        else:
            break
    tour = TR.load("g")
    sets = [c for c in tour["changes"] if c.get("knob")]
    check(not any(c["knob"] == "afr" for c in sets), "eye lag: the alternate-eye setting was never touched (faster or not)")
    check(any(c["knob"] == "shadows" and c["dir"] == "raise" and "stepping guard" in str(c.get("result")) for c in sets),
          "stepped: the shadows raise ran faster but stepped, and was refused")
    check(tour["levels"]["shadows"] == 1 and tour["ceilings"].get("shadows") == 2,
          "stepped: put back, and never tried again (its ceiling)")
    F.apply("g")
    text = "\n".join(F.result("g"))
    check("refused by the stepping guard" in text and "uneven frames rose" in text,
          "the result says the guard refused it, and why")
    check("Alternate eye rendering: never changed: it puts the two eyes at different moments" in text,
          "the result says the eye-lag setting is never changed, and why")
    print("guard_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
