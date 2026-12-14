"""seen_test.py - what the game really uses (engine/seen.py, Tefa 2026-12-14: "sometimes when files are changed, in game
settings still show what was there before"), DONE refused outside play (F-420), a setting the game did not take put
back and never tuned again, and the second try before a tour gives up (OPT-080). Exit 0 = pass."""
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
fails = 0


def check(ok, what):
    global fails
    print(("  ok    " if ok else "FAIL: ") + what)
    fails += not ok


def main():
    t = tempfile.mkdtemp(prefix="optimizer-seen-")
    try:
        os.environ.update({"OPTIMIZER_DIR": os.path.join(t, "optimizer"), "OPTIMIZER_FAKE_RUNNING": "1"})
        from engine import finish as F
        from engine import seen as SE
        from engine import tour as T
        exe = os.path.join(t, "game", "g.exe")
        os.makedirs(os.path.dirname(exe))
        live = os.path.join(t, "game", "data", "live.json")
        os.makedirs(os.path.dirname(live))
        pack = {"name": "g", "seen": {"reader": "r.lua", "install_to": "{exe_dir}\\autorun\\r.lua",
                                      "file": "{exe_dir}\\data\\live.json"}}
        ini = os.path.join(t, "game", "config.ini")
        with open(ini, "w") as f:
            f.write("[RenderConfig]\nAntiAliasing=FXAA_TAA\nSSRSetting=true\n")
        aa = {"id": "aa", "label": "Anti-aliasing", "kind": "ini", "file": ini, "section": "[RenderConfig]",
              "key": "AntiAliasing", "steps": ["FXAA", "FXAA_TAA"], "keep": ini, "seen": {"key": "AntiAliasing"}}
        ssr = {"id": "ssr", "label": "Reflections", "kind": "ini", "file": ini, "section": "[RenderConfig]",
               "key": "SSRSetting", "steps": ["false", "true"], "keep": ini, "shows": 2, "cost": 2,
               "seen": {"key": "SSRSetting", "as": {"true": ["ON", "CUSTOM"], "false": ["OFF"]}}}

        check(SE.in_play(pack, exe) is False, "a pack with a reader and no reading yet: not in play")
        check(SE.in_play({"name": "g"}, exe) is None, "a pack with no reader: not known (frames alone decide)")
        with open(live, "w") as f:
            json.dump({"t": 1, "n": 1, "in_play": False, "render": {"AntiAliasing": "NONE", "SSRSetting": "CUSTOM"}}, f)
        check(SE.in_play(pack, exe) is False, "the title screen: not in play")
        with open(live, "w") as f:
            json.dump({"t": 2, "n": 2, "in_play": True, "render": {"AntiAliasing": "NONE", "SSRSetting": "CUSTOM"}}, f)
        check(SE.in_play(pack, exe) is True, "a player in the world: in play")
        old = time.time() - 60
        os.utime(live, (old, old))
        check(SE.read(pack, exe) is None, "a reading a minute old is from a game that has gone: not used")
        os.utime(live, None)

        mm = SE.mismatches(pack, exe, [aa, ssr], {"aa": 1, "ssr": 1})
        check([m[0]["id"] for m in mm] == ["aa"], "the forced-off anti-aliasing is found; reflections 'CUSTOM' = On")

        os.makedirs(os.path.join(t, "optimizer", "g"), exist_ok=True)
        T.save("g", {"game": "g", "exe": exe, "knobs": [aa, ssr], "levels": {"aa": 0, "ssr": 1},
                     "start": {"aa": 1, "ssr": 1}, "phase": "tuning", "spots": {}, "changes": [],
                     "pending": {"knob": "aa", "from": 1, "to": 0, "dir": "lower"}})
        with open(ini, "w") as f:
            f.write("[RenderConfig]\nAntiAliasing=FXAA\nSSRSetting=true\n")
        lines = T.not_taken("g", [(aa, "FXAA", "NONE")])
        tour = T.load("g")
        check(tour["not_taken"] == ["aa"] and tour["levels"]["aa"] == 1 and tour["pending"] is None and lines,
              "a setting the game did not take: back to its start step, its pending change dropped, said in words")
        check(T.not_taken("g", [(aa, "FXAA", "NONE")]) == [], "the same setting twice: said once")
        check(F.needs_write("g"), "its file still says the changed value: the end must write it back")
        tour["phase"] = "applying"
        T.save("g", tour)
        os.environ["OPTIMIZER_FAKE_RUNNING"] = "0"
        F.apply("g")
        check("AntiAliasing=FXAA_TAA" in open(ini).read(), "the end writes it back to where it started")

        # OPT-080: nothing left to lower but a setting dropped after one reading that seemed to buy nothing
        T.save("g", {"game": "g", "exe": exe, "knobs": [ssr], "levels": {"ssr": 1}, "start": {"ssr": 1},
                     "ceilings": {}, "phase": "tuning", "spots": {}, "changes": [], "steps": 0, "round": 0,
                     "tune_verdict": {"result": "fails", "bound": "card", "room": False}, "no_help": ["ssr"]})
        tour = T.load("g")
        step = T._tune("g", tour)
        check(step is not None and step.get("knob") == "ssr" and tour.get("second_try") == ["ssr"],
              "nothing else left: the dropped setting gets one more try")
        tour["no_help"] = ["ssr"]
        step = T._tune("g", tour)
        check(step is None, "after its second try it is not tried a third time (no loop)")
        tour = {"game": "g", "exe": exe, "knobs": [ssr], "levels": {"ssr": 1}, "start": {"ssr": 1}, "ceilings": {},
                "phase": "tuning", "spots": {}, "changes": [], "steps": 0, "round": 0, "no_help": ["ssr"],
                "tune_verdict": {"result": "fails", "bound": "card", "room": False},
                "guarded": [{"knob": "ssr", "dir": "lower", "why": "stepped"}]}
        check(T._tune("g", tour) is None, "a setting the stepping guard refused never gets a second try")
        # the end window's numbers (Tefa 2026-12-14): settings changed, start / end frame rate, big and small gains
        from engine import finish as F2
        sh = dict(ssr, id="shadows", label="Shadows", steps=["LOW", "HIGH", "HIGHEST"])
        fl = dict(ssr, id="filter", label="Filter", steps=["x4", "x16"])
        tour = {"knobs": [sh, fl, ssr], "levels": {"shadows": 0, "filter": 0, "ssr": 1},
                "start": {"shadows": 2, "filter": 1, "ssr": 1}, "phase": "done", "target": 72, "stamp": "s",
                "tuning_spot": "p1", "spots": {"p1": {"first": {"summary": {"fps": 60, "low1_fps": 50}},
                                                    "last": {"summary": {"fps": 70, "low1_fps": 66}}}},
                "changes": [{"knob": "shadows", "from": 2, "to": 1, "dir": "lower", "before": {"fps": 60},
                             "after": {"fps": 66}, "result": "fails"},
                            {"knob": "shadows", "from": 1, "to": 0, "dir": "lower", "before": {"fps": 66},
                             "after": {"fps": 69.5}, "result": "fails"},
                            {"knob": "filter", "from": 1, "to": 0, "dir": "lower", "before": {"fps": 69.5},
                             "after": {"fps": 70}, "result": "holds"},
                            {"knob": "ssr", "from": 1, "to": 0, "dir": "lower", "before": {"fps": 70},
                             "after": {"fps": 70}, "result": "fails, no help: taken back"}]}
        e = F2.end_summary(tour)
        check([c["label"] for c in e["changed"]] == ["Shadows", "Filter"], "the end window lists only what changed")
        check(e["start_fps"] == 60 and e["final_fps"] == 70, "the end window has the start and the end frame rate")
        check(len(e["big"]) == 1 and e["big"][0].startswith("Shadows: +9.5") and e["small"][0].startswith("Filter"),
              "shadows (+9.5) is a biggest contributor, the filter (+0.5) a small gain, a taken-back one in neither")
        # Tefa 2026-12-14: "it did tune it to 90 fps, not the target 72": the two readings of that run
        from engine import decide as D
        base = {"frames": 2400, "late_pct": 0.0, "target": 72.0, "work_p95_ms": 10, "frame_ms": 13.89}
        v = D.verdict(dict(base, fps=80.5, low1_fps=69.5), {"load_avg": 93.9})
        check(v["result"] == "holds" and not v["room"], "90% picture size (80.5, slowest 1% 69.5, none late) holds")
        v = D.verdict(dict(base, fps=90.0, low1_fps=82.4), {"load_avg": 91.1})
        check(v["result"] == "holds" and v["room"], "at 90 a second for a target of 72, a busy card still has room")
    finally:
        shutil.rmtree(t, ignore_errors=True)
    print("seen_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
