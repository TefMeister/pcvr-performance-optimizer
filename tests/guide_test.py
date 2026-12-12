"""guide_test.py - guided mode's prompt exchange (OPT-070, engine/guide.py): a prompt and its answer pass through two
files; an answer to another prompt is ignored; a refused DONE / CLOSED rewrites the prompt's why line and keeps waiting;
Stop ends the wait; DONE needs fresh frames from the game, CLOSED needs the game gone. Exit 0 = pass."""
import json
import os
import shutil
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
fails = 0


def check(ok, what):
    global fails
    print(("  ok    " if ok else "FAIL: ") + what)
    fails += not ok


def press(game_dir, prompt_id, button):
    with open(os.path.join(game_dir, "guide-answer.json"), "w", encoding="utf-8") as f:
        json.dump({"id": prompt_id, "button": button}, f)


def main():
    t = tempfile.mkdtemp(prefix="optimizer-guide-")
    try:
        os.environ.update({"OPTIMIZER_DIR": os.path.join(t, "optimizer"), "OPTIMIZER_FAKE_RUNNING": "1"})
        from engine import guide as GD
        from engine import settings as C
        g = "pretend"
        gd = C.game_dir(g)

        pid = GD.ask(g, "Start the game and go to the church.", "", ["DONE", "Skip this place"])
        shown = json.load(open(os.path.join(gd, "guide.json"), encoding="utf-8"))
        check(shown["id"] == pid and shown["buttons"] == ["DONE", "Skip this place"], "the prompt is written with its buttons")
        press(gd, "someone-else", "DONE")
        check(GD.answer(g, pid) is None, "an answer to another prompt is ignored")
        press(gd, pid, "DONE")
        check(GD.answer(g, pid) == "DONE", "the answer to this prompt is read")

        pid = GD.ask(g, "Close the game. Press CLOSED when it is closed.", "", ["CLOSED"])
        check(not os.path.exists(os.path.join(gd, "guide-answer.json")), "a new prompt clears the old answer")
        tries, whys = [], []

        def refuse_once(button):
            tries.append(button)
            return "the game is still running: close it first" if len(tries) == 1 else None

        def person():
            press(gd, pid, "CLOSED")
            for _ in range(40):
                time.sleep(0.1)
                cur = json.load(open(os.path.join(gd, "guide.json"), encoding="utf-8"))
                if cur.get("why"):
                    whys.append(cur["why"])
                    break
            press(gd, pid, "CLOSED")
        th = threading.Thread(target=person)
        th.start()
        got = GD.wait(g, pid, check=refuse_once)
        th.join()
        check(got == "CLOSED" and len(tries) == 2, "a refused press keeps waiting; the next press is accepted")
        check(whys and "still running" in whys[0], "the refusal is shown as the prompt's why line")

        pid = GD.say(g, "Stand still: measuring, 30 s.")
        check(json.load(open(os.path.join(gd, "guide.json"), encoding="utf-8"))["buttons"] == [],
              "an information step has no button")
        pid = GD.ask(g, "Start the game.", "", ["DONE"])
        check(GD.wait(g, pid, stop_check=lambda: True) is None, "Stop ends the wait")

        exe = "pretend_game.exe"
        check("not drawing" in (GD.frames_fresh(exe) or ""), "no meter reading: DONE is refused")
        os.makedirs(C.meter_dir(), exist_ok=True)
        live = os.path.join(C.meter_dir(), "pretend_game.live.json")
        json.dump({"fps": 70.0}, open(live, "w"))
        check(GD.frames_fresh(exe) is None, "fresh frames: DONE is accepted")
        old = time.time() - 30
        os.utime(live, (old, old))
        check("not drawing" in (GD.frames_fresh(exe) or ""), "a 30 s old reading: DONE is refused")
        json.dump({"fps": 0}, open(live, "w"))
        check("not drawing" in (GD.frames_fresh(exe) or ""), "a fresh reading with no frames: DONE is refused")

        os.environ["OPTIMIZER_FAKE_RUNNING"] = "1"
        check("still running" in (GD.closed(exe) or ""), "the game still running: CLOSED is refused")
        os.environ["OPTIMIZER_FAKE_RUNNING"] = "0"
        check(GD.closed(exe) is None, "the game gone: CLOSED is accepted")

        # OPT-073 (Tefa 2026-12-12: "a button that says frozen/crashed, so it knows that the data is void and has to be
        # measured again from the start of the game"): the window writes guide-frozen.json at any step
        t0 = time.time()
        check(not GD.frozen(g, t0 - 1), "no Frozen / crashed press yet")
        with open(os.path.join(gd, "guide-frozen.json"), "w", encoding="utf-8") as f:
            json.dump({"at": t0}, f)
        check(GD.frozen(g, t0 - 1), "a Frozen / crashed press after the run started counts")
        check(not GD.frozen(g, t0 + 1), "a press from before (an earlier run, or one already handled) does not")
        GD.clear(g)
        check(not os.path.exists(os.path.join(gd, "guide.json")) and not os.path.exists(
            os.path.join(gd, "guide-answer.json")) and not os.path.exists(os.path.join(gd, "guide-frozen.json")),
              "clear removes the step, its answer and a Frozen / crashed press")
    finally:
        shutil.rmtree(t, ignore_errors=True)
    print("guide_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
