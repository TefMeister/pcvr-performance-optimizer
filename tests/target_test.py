"""target_test.py - the refresh-rate target (OPT-002, Tefa 2026-12-12: "there has to be option for the refresh rate
up to 144"): only 72, 80, 90, 100, 120 and 144 are taken; a picked target reaches the toolbox (its server line), the
AI's prompt, the tour, the verdicts and the result; a headset running slower than the target is said in the result;
the last pick is remembered per game. Nothing is started. Exit 0 = pass."""
import contextlib
import io
import json
import os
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


def rows(interval_ms, period_ms, n=900):
    t, out = 0.0, []
    for _ in range(n):
        t += interval_ms
        out.append({"t_ms": t, "interval_ms": interval_ms, "period_ms": period_ms, "work_ms": interval_ms * 0.6})
    return out


def main():
    t = tempfile.mkdtemp(prefix="optimizer-target-")
    os.environ["OPTIMIZER_DIR"] = os.path.join(t, "optimizer")
    os.environ["OPTIMIZER_PACKS_DIR"] = os.path.join(HERE, "packs")
    os.environ["OPTIMIZER_PRETEND_HOME"] = os.path.join(t, "home")
    os.environ["OPTIMIZER_PRETEND_SAVES"] = os.path.join(t, "saves")
    os.environ["OPTIMIZER_UEVR_BASE"] = "http://127.0.0.1:9"
    os.environ["OPTIMIZER_FAKE_RUNNING"] = "0"
    os.makedirs(os.environ["OPTIMIZER_PRETEND_SAVES"])
    os.makedirs(os.environ["OPTIMIZER_PRETEND_HOME"])
    open(os.path.join(os.environ["OPTIMIZER_PRETEND_SAVES"], "SaveGameData_0.sav"), "w").write("x")
    from engine import settings as C
    from engine import pack as P
    from engine import read as R
    from engine import decide as D
    from engine import tour as T
    from engine import finish as F
    from runner import run
    from toolbox import tools

    # only the six rates
    check(C.TARGETS_HZ == (72, 80, 90, 100, 120, 144), "the picker's rates: 72, 80, 90, 100, 120, 144")
    check(all(C.target_hz(str(h)) == h for h in C.TARGETS_HZ), "each of them is taken, as text or number")
    for bad in ("75", "60", "abc", "90.5", None):
        try:
            C.target_hz(bad)
            check(False, f"'{bad}' is refused")
        except SystemExit as e:
            check("72, 80, 90, 100, 120, 144" in str(e), f"'{bad}' is refused in plain words")

    # the runner: a picked target goes to the toolbox's server line and the prompt; none picked: the pack's 72
    cmd, prompt = run.build("pretend", "claude-code", target="120")
    cfg = json.load(open(cmd[cmd.index("--mcp-config") + 1], encoding="utf-8"))
    args = cfg["mcpServers"]["optimizer"]["args"]
    check(args[-2:] == ["--target", "120"], "a picked target reaches the toolbox's server line")
    check("target: 120 frames a second" in prompt, "the AI's prompt names the target")
    cmd, prompt = run.build("pretend", "claude-code")
    cfg = json.load(open(cmd[cmd.index("--mcp-config") + 1], encoding="utf-8"))
    check("--target" not in cfg["mcpServers"]["optimizer"]["args"] and "target: 72 frames" in prompt,
          "nothing picked: the toolbox gets no target, the prompt says the pack's 72")
    try:
        run.build("pretend", "claude-code", target="75")
        check(False, "the runner refuses 75")
    except SystemExit:
        check(True, "the runner refuses 75")

    # the last pick, per game
    os.makedirs(C.game_dir("pretend"), exist_ok=True)
    json.dump({"target": 90}, open(os.path.join(C.game_dir("pretend"), "target.json"), "w"))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        run.main(["pretend", "--last-target"])
    check(out.getvalue().strip() == "90", "the window can ask for the last target picked for a game")

    # the toolbox: the tour holds the picked target; preflight and progress say it
    box = tools.Box("pretend", target=144)
    res = box.spots_find()
    tour = T.load("pretend")
    check(tour["target"] == 144 and tour["target_picked"] and "144" in res["say"],
          "spots_find starts the tour at the picked target and says it")
    tools.write_progress(box, "x")
    prog = json.load(open(os.path.join(C.game_dir("pretend"), "progress.json"), encoding="utf-8"))
    check(prog.get("target") == 144, "the window's progress file carries the target")
    check(any("144" in n for n in box.preflight()["notes"]), "preflight's notes name the target")
    box90 = tools.Box("pretend")
    box90.spots_find()
    check(T.load("pretend")["target"] == 72 and not T.load("pretend")["target_picked"],
          "no target picked: the pack's own (72)")

    # verdicts: 11.1 ms frames hold at 90 but not at 120 on a 120 Hz headset
    s90 = R.summarize(rows(11.1, 11.1), 90)
    s120 = R.summarize(rows(11.1, 8.33), 120)
    check(D.verdict(s90, None)["result"] == "holds", "90 a second holds a 90 target")
    check(D.verdict(s120, None)["result"] == "fails" and s120["target"] == 120,
          "the same frames fail a 120 target on a 120 Hz headset")
    check("against 120" in D.plain(s120, None, D.verdict(s120, None)), "the verdict's line names the target")

    # the result: the target and where it came from; a headset slower than the target is said
    box = tools.Box("pretend", target=120)
    box.spots_find()
    tour = T.load("pretend")
    sid = list(tour["spots"] or {"slot0": 0})[0] if tour["spots"] else "slot0"
    s = R.summarize(rows(11.1, 11.1), 120)                 # a 90 Hz pretend headset, 120 picked
    tour["spots"][sid] = {"status": "done", "crashes": 0, "deaths": 0, "god": False, "label": "slot 0",
                          "last": {"summary": s, "gpu": None, "verdict": D.verdict(s, None), "levels": {}}}
    T.save("pretend", tour)
    lines = F.result("pretend")
    check(lines[1].startswith("Target: 120 frames a second (the refresh rate picked in the window)"),
          "the result names the target and that it was picked")
    check(any("ran at 90 Hz, below the 120 picked" in ln for ln in lines),
          "a headset slower than the target is said in the result")

    print("target_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
