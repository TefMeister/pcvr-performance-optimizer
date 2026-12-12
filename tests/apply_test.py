"""apply_test.py - writing the settings at the end (OPT-070, found in the first real guided run 2026-12-12: nothing had
changed, yet the person was asked to close the game "to write the settings"). needs_write() says whether any file must
be written; with nothing to write, apply() finishes even while the game runs and writes no file; with a change, it
still refuses while the game runs. Exit 0 = pass."""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
fails = 0


def check(ok, what):
    global fails
    print(("  ok    " if ok else "FAIL: ") + what)
    fails += not ok


def main():
    t = tempfile.mkdtemp(prefix="optimizer-apply-")
    try:
        os.environ.update({"OPTIMIZER_DIR": os.path.join(t, "optimizer"), "OPTIMIZER_FAKE_RUNNING": "1"})
        from engine import finish as F
        from engine import tour as T
        ini = os.path.join(t, "game.ini")
        with open(ini, "w") as f:
            f.write("[S]\nScale=1.0\n")
        knob = {"id": "scale", "label": "Picture size", "kind": "ini", "file": ini, "section": "[S]", "key": "Scale",
                "steps": ["0.8", "0.9", "1.0"], "keep": ini}
        os.makedirs(os.path.join(t, "optimizer", "g"), exist_ok=True)
        T.save("g", {"game": "g", "exe": os.path.join(t, "g.exe"), "knobs": [knob], "levels": {"scale": 2},
                     "start": {"scale": 2}, "phase": "applying", "spots": {}})
        check(not F.needs_write("g"), "nothing changed: no file needs writing")
        lines = F.apply("g")
        check(T.load("g")["phase"] == "done" and any("unchanged" in l for l in lines),
              "nothing changed: the settings step finishes while the game runs")
        check(open(ini).read() == "[S]\nScale=1.0\n", "nothing changed: no file was written")
        tour = T.load("g")
        tour.update({"levels": {"scale": 1}, "phase": "applying"})
        T.save("g", tour)
        check(F.needs_write("g"), "a change: a file needs writing")
        lines = F.apply("g")
        check(T.load("g")["phase"] == "applying" and "still running" in lines[0],
              "a change: refused while the game runs (it could write its own settings over ours as it quits)")
    finally:
        shutil.rmtree(t, ignore_errors=True)
    print("apply_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
