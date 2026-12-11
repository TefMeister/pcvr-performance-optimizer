"""headset_faults_test.py - the faults of the first real-headset tour of Silent Hill 2 (2026-11-22, FAULTS.md F-037,
F-038, F-046), fixed 2026-12-11 and driven here with the pretend game in a temp folder:
  - a run with the headset ticked says "the real headset" in its result (it said "the pretend headset");
  - report_crash with no crash sign (a start quit by hand) is a stop, not a crash: the spot is not dropped;
  - report_crash with the crash line in the game's log is still a crash;
  - a crash reporter left up from an earlier crash is closed before the next launch (two starts sat 3 minutes).
Nothing real is closed: the reporter count is faked (OPTIMIZER_FAKE_REPORTER). Exit 0 = pass."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
fails = 0


def check(ok, what):
    global fails
    print(("  ok    " if ok else "FAIL: ") + what)
    fails += not ok


def main():
    import toolbox_test as TB
    t, home, saves, env = TB.setup()
    TB.vr_files(home)
    os.environ.update(env)
    os.environ["OPTIMIZER_FAKE_REPORTER"] = "0"
    from engine import finish as F
    from engine import tour as T
    from toolbox import game as G
    from toolbox import tools as TL

    box = TL.Box("pretend")
    pre = box.preflight(headset=True)
    check(pre["ok"], "preflight passes for the pretend game (" + pre["say"] + ")")
    box.spots_find()
    check(T.load("pretend")["headset"] is True, "F-037: the headset ticked at preflight reaches the tour")
    text = "\n".join(F.result("pretend"))
    check("the real headset" in text and "pretend headset (OpenXR" not in text,
          "F-037: the result of a headset run says the real headset")

    st = T.next_step("pretend")
    sid = T.load("pretend")["at"]
    G._mark_log_start(box.pack)
    said = box.report_crash()["say"]
    e = T.load("pretend")["spots"][sid]
    check(e["crashes"] == 0 and e.get("stops") == 1 and e["status"] != "unreachable" and "no crash sign" in said,
          f"F-037: a stop with no crash sign is booked as a stop, the spot kept ({said[:60]})")
    with open(os.path.join(home, "log.txt"), "a", encoding="utf-8") as f:
        f.write("PRETEND CRASH\n")
    said = box.report_crash()["say"]
    e = T.load("pretend")["spots"][sid]
    check(e["crashes"] == 1 and "crashed" in said, "a stop with the crash line in the log is still a crash")
    del st

    os.environ["OPTIMIZER_FAKE_REPORTER"] = "2"
    box.preflight(headset=True)
    out = box.launch_game(headset=True)
    check(os.environ["OPTIMIZER_FAKE_REPORTER"] == "0" and "closed 2 crash reporter" in out["say"],
          f"F-038/F-046: two crash reporters left up are closed before the launch ({out['say'][:70]})")
    box.quit_game()
    print("headset_faults_test: %s" % ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
