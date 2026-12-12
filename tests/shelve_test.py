"""shelve_test.py - every tour shelved for Gold Digger (OPT-009): at a tour's end its card (the tour, the result, the
spots, the markers, and the costs table: every change with its numbers before and after) is written once, and handed
to Gold Digger on the shelf "optimizer" under the game's Lanes project when Gold Digger is there (a pretend gd.py here
records what it was given); without it the card stays and the result says where. Exit 0 = pass."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
fails = 0
T = tempfile.mkdtemp(prefix="optimizer-shelve-")
os.environ["OPTIMIZER_DIR"] = os.path.join(T, "optimizer")
os.environ["OPTIMIZER_NO_GPU"] = "1"
os.environ["OPTIMIZER_NO_BEGONE"] = "1"
os.environ["OPTIMIZER_FAKE_RUNNING"] = "0"


def check(ok, what):
    global fails
    print(("  ok    " if ok else "FAIL: ") + what)
    fails += not ok


def main():
    from guard_test import rows
    from engine import tour as TR, finish as F
    gd = os.path.join(T, "gd.py")
    got = os.path.join(T, "gd-got.json")
    open(gd, "w").write("import json,sys\njson.dump(sys.argv[1:], open(%r, 'w'))\n" % got)
    os.environ["OPTIMIZER_GD"] = gd
    ini = os.path.join(T, "g.ini")
    open(ini, "w").write("Shadows=1\n")
    pack = {"name": "sg", "exe": "sg.exe", "lanes_prefix": "shelf-test-vr", "godmode": None, "settle": 0,
            "settings": {"knobs": [{"id": "shadows", "label": "Shadows", "kind": "ini", "file": ini, "key": "Shadows",
                                    "steps": ["0", "1", "2"], "floor": 0, "shows": 2, "cost": 2, "restart": True,
                                    "keep": ini}]},
            "spots_find": {"levels": [{"id": "busy"}], "level_reach": "console"}}
    TR.begin("sg", pack, build="b1")
    for _ in range(200):                     # failing at 60: the tour lowers shadows to 0 (66), then holds
        st = TR.next_step("sg")
        if st["do"] == "reach":
            TR.arrived("sg")
        elif st["do"] == "settle_wait":
            TR.settled("sg")
        elif st["do"] == "look_and_measure":
            TR.measured("sg", rows({0: 80, 1: 60, 2: 50}[TR.load("sg")["levels"]["shadows"]]), {"load_avg": 98})
        elif st["do"] == "set":
            TR.changed("sg", st["knob"], st["to"])
        elif st["do"] == "connector_cost":
            TR.cost("sg", 1.0, 1.0)
        else:
            break
    F.apply("sg")
    lines = F.result("sg")
    tour = TR.load("sg")
    card = os.path.join(os.environ["OPTIMIZER_DIR"], "sg", "tours", tour["stamp"])
    check(all(os.path.isfile(os.path.join(card, n)) for n in ("tour.json", "result.txt", "costs.tsv", "spots.json")),
          "the card: the tour, the result, the costs table and the spots")
    cost = open(os.path.join(card, "costs.tsv"), encoding="utf-8").read().splitlines()
    row = dict(zip(cost[0].split("\t"), cost[1].split("\t")))
    check(row["setting"] == "shadows" and row["dir"] == "lower" and row["from"] == "1" and row["to"] == "0"
          and float(row["fps_before"]) == 60 and float(row["fps_after"]) == 80 and float(row["ms"]) > 4,
          "costs.tsv: the change with its numbers before and after, and the ms it saved")
    args = json.load(open(got))
    check(args[:2] == ["add", "shelf-test-vr"] and args[-2:] == ["--shelf", "optimizer"] and args[2] == card,
          "Gold Digger got the card, under the game's Lanes project, on the shelf 'optimizer'")
    check("shelved for Gold Digger" in lines[-1] and "shelved for Gold Digger" in open(
        os.path.join(card, "result.txt"), encoding="utf-8").read(), "the result says it was shelved (the card's copy too)")
    text = "\n".join(lines)
    check("WHERE IT STARTED" in text and "Shadows: 1" in text and "60 a second" in text,
          "the result logs the starting settings and each place's first frame rate (OPT-036)")
    check("WHAT IT TRIED, AND WHAT HELPED" in text and "Shadows 1 -> 0" in text and ": KEPT" in text
          and "1 of 1 place(s) better" in text, "the result says what was changed, what it did, and before / after")
    os.remove(got)
    F.result("sg")
    check(not os.path.exists(got), "shelved once per tour, not at every result")
    os.environ["OPTIMIZER_GD"] = ""
    TR.begin("sg", pack, build="b1")
    TR.stop("sg", "test")
    lines = F.result("sg")
    check("kept at" in lines[-1] and "without it nothing is shelved" in lines[-1],
          "without Gold Digger the card is kept, and the result says where")
    print("shelve_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
