"""methods_test.py - the ways the picture is made as choices a tour tries (OPT-034): a "method" setting reads which way is
in place and writes all of a way's parts; a way that adds eye lag is never tried; each other way is tried once at the
tuning spot and the fastest that passes the stepping guard is kept (a faster but stepped way is not); a headset run
compares the OpenXR runtimes on the same connection (the active one and SteamVR), a pretend run does not; the runtime
is given to the start only and never written; the result lists every way. Exit 0 = pass."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
fails = 0
T = tempfile.mkdtemp(prefix="optimizer-methods-")
os.environ.update({"OPTIMIZER_DIR": os.path.join(T, "optimizer"), "OPTIMIZER_NO_GPU": "1", "OPTIMIZER_NO_BEGONE": "1",
                   "OPTIMIZER_GD": "", "OPTIMIZER_FAKE_RUNNING": "0",
                   "OPTIMIZER_ACTIVE_RUNTIME_JSON": "C:\\VD\\OpenXR\\virtualdesktop-openxr.json",
                   "OPTIMIZER_STEAMVR_JSON": "C:\\Steam\\steamapps\\common\\SteamVR\\steamxr_win64.json"})


def check(ok, what):
    global fails
    print(("  ok    " if ok else "FAIL: ") + what)
    fails += not ok


def main():
    from guard_test import rows
    from engine import knobs as K, settings as C, tour as TR, finish as F, methods as MT
    cfg = os.path.join(T, "config.txt")
    open(cfg, "w").write("VR_RenderingMethod=0\nVR_SyncedSequentialMethod=0\n")
    way = lambda a, b: {"set": [{"kind": "ini", "file": cfg, "key": "VR_RenderingMethod", "value": a},
                                {"kind": "ini", "file": cfg, "key": "VR_SyncedSequentialMethod", "value": b}]}
    knob = {"id": "render", "label": "How the eyes are drawn", "kind": "method", "steps": ["native", "seq", "seq2", "afr"],
            "methods": {"native": dict(way("0", "0"), label="Native stereo"), "seq": dict(way("1", "0"), label="Sequential"),
                        "seq2": dict(way("1", "1"), label="Sequential, skip draw"),
                        "afr": dict(way("2", "0"), label="Alternating eyes", adds_eye_lag=True)},
            "default": 0, "floor": 0, "shows": 1, "cost": 2, "restart": True, "keep": cfg}
    check(not C.check_profile({"knobs": [knob]}), "a method setting passes the check")
    check(C.check_profile({"knobs": [dict(knob, steps=["native", "x"])]}), "every way needs its entry")
    check(K.get_value(knob, {}) == "native", "the way in place is read from its parts")
    K.set_value(knob, "seq2", {}, "m")
    check(open(cfg).read() == "VR_RenderingMethod=1\nVR_SyncedSequentialMethod=1\n" and K.get_value(knob, {}) == "seq2",
          "a way writes all of its parts")
    K.restore_all("m")

    # the tour: native 70 (fails), seq 80 (holds better), seq2 85 but stepped, afr never tried
    pack = {"name": "m", "exe": "m.exe", "godmode": None, "settle": 0, "settings": {"knobs": [knob]},
            "spots_find": {"levels": [{"id": "busy"}], "level_reach": "console"}}
    TR.begin("m", pack, build="b1")
    tried = []
    for _ in range(200):
        st = TR.next_step("m")
        if st["do"] == "reach":
            TR.arrived("m")
        elif st["do"] == "settle_wait":
            TR.settled("m")
        elif st["do"] == "look_and_measure":
            w = knob["steps"][TR.load("m")["levels"]["render"]]
            tried.append(w)
            TR.measured("m", rows({"native": 70, "seq": 80, "seq2": 85}[w], uneven=(w == "seq2")), {"load_avg": 97})
        elif st["do"] == "set":
            TR.changed("m", st["knob"], st["to"])
        elif st["do"] == "connector_cost":
            TR.cost("m", 1.0, 1.0)
        else:
            break
    tour = TR.load("m")
    check("afr" not in tried, "eye lag: the alternating-eyes way is never tried")
    check("seq" in tried and "seq2" in tried, "every other way is tried once")
    check(tour["methods"]["chosen"]["render"] == "seq" and knob["steps"][tour["levels"]["render"]] == "seq",
          "kept: the fastest way that passes the stepping guard (not the faster stepped one)")
    F.apply("m")
    text = "\n".join(F.result("m"))
    check("THE WAYS THE PICTURE WAS MADE" in text and "Sequential: " in text and "<- KEPT" in text
          and "Alternating eyes: never tried: it puts the two eyes at different moments" in text,
          "the result lists every way with its numbers, the one kept, and the one never tried")

    # the runtime: a headset run compares the active one and SteamVR; a pretend run does not
    rk = MT.runtime_knob()
    check(rk and rk["steps"] == ["active", "steamvr"] and rk["kind"] == "launch_choice" and rk["env"] == "XR_RUNTIME_JSON",
          "the runtimes on the same connection: the active one (Virtual Desktop here) and SteamVR")
    TR.begin("m2", dict(pack, name="m2", settings={"knobs": []}), build="b1", headset=True)
    check(any(k["id"] == "runtime" for k in TR.load("m2")["knobs"]), "a headset run gets the runtime choice")
    TR.begin("m3", dict(pack, name="m3", settings={"knobs": []}), build="b1", headset=False)
    check(not any(k["id"] == "runtime" for k in TR.load("m3")["knobs"]), "a pretend run does not (one runtime)")
    os.environ["OPTIMIZER_STEAMVR_JSON"] = ""
    check(MT.runtime_knob() is None, "no SteamVR: nothing to compare")
    check(K.set_value(rk, "steamvr", {}, "m2") == (None, None), "the runtime is never written to a file")
    print("methods_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
