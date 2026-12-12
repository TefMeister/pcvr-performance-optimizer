"""guided_test.py - guided mode end to end (OPT-070): runner/guided.py walks a person through the whole tour of the
pretend game. The test plays the person: it reads each prompt (guide.json), starts and closes the pretend game itself,
and presses the window's buttons (guide-answer.json). It checks DONE is refused before the game draws, CLOSED is
refused while the game still runs, the tour ends done with its result, the saves are untouched, nothing was killed, and
the runner itself never started or closed the game. Then: the game closed during measuring (the tour asks again), and
"Skip this place". Exit 0 = pass."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
fails = 0
LIMIT_S = 600


def check(ok, what):
    global fails
    print(("  ok    " if ok else "FAIL: ") + what)
    fails += not ok


def sha_dir(d):
    return {n: hashlib.sha256(open(os.path.join(d, n), "rb").read()).hexdigest() for n in sorted(os.listdir(d))}


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


class Person:
    """Plays the person at the controls. mode: 'normal', 'close_while_measuring', 'skip_first' or 'frozen'."""

    def __init__(self, gdir, mode="normal"):
        self.gdir, self.mode = gdir, mode
        self.seen = []                 # (line, why) of every prompt, in order
        self.refused_done = self.refused_closed = False
        self.closed_mid_measure = self.skipped = False
        self.froze = None              # the tour's stamp when Frozen / crashed was pressed
        self.done_tries = {}
        self.run_kind = None

    def press(self, pid, button):
        with open(os.path.join(self.gdir, "guide-answer.json"), "w", encoding="utf-8") as f:
            json.dump({"id": pid, "button": button}, f)

    def start_game(self):
        """The window's "Start the game (pretend headset)" button: runner/guided.py --start-game."""
        r = subprocess.run([sys.executable, os.path.join(ROOT, "runner", "guided.py"), "pretend", "--start-game"],
                           env=dict(os.environ), capture_output=True, text=True, timeout=200)
        self.start_said = r.stdout
        self.start_presses = getattr(self, "start_presses", 0) + 1

    def close_game(self):
        from engine import pack as P
        from toolbox import game as G
        G.quit_game(P.load("pretend"))

    def running(self):
        return os.path.exists(os.environ["OPTIMIZER_RUNNING_FILE"])

    def drawing(self):
        return read(os.path.join(os.environ["OPTIMIZER_DIR"], "meter", "pretend_game.live.json")) is not None

    def act(self, p):
        line, pid, buttons = p["line"], p["id"], p.get("buttons") or []
        if line.startswith("Start the game"):
            n = self.done_tries.get(pid, 0)
            self.done_tries[pid] = n + 1
            if self.mode == "skip_first" and not self.skipped:
                self.skipped = True
                self.press(pid, "Skip this place")
                return
            if n == 0 and not self.refused_done:
                self.press(pid, "DONE")                  # too early: nothing drawing yet
                return
            if "not drawing" in (p.get("why") or ""):
                self.refused_done = True
            if not self.running():
                self.start_game()
                for _ in range(100):
                    if self.drawing():
                        break
                    time.sleep(0.1)
            self.press(pid, "DONE")
        elif line.startswith("Close the game"):
            if not self.refused_closed:
                if "still running" in (p.get("why") or ""):
                    self.refused_closed = True
                else:
                    self.press(pid, "CLOSED")            # too early: the game still runs
                    return
            if self.running():
                self.close_game()
            self.press(pid, "CLOSED")
        elif line.startswith("Stand still") and "measuring" in line and self.mode == "close_while_measuring" \
                and not self.closed_mid_measure and self.running():
            self.closed_mid_measure = True
            self.close_game()
        elif line.startswith("Stand still") and "measuring" in line and self.mode == "frozen" and self.froze is None:
            self.froze = (read(os.path.join(self.gdir, "tour.json")) or {}).get("stamp") or "?"
            with open(os.path.join(self.gdir, "guide-frozen.json"), "w", encoding="utf-8") as f:
                json.dump({"at": time.time()}, f)        # the window's Frozen / crashed button (OPT-073)

    def play(self, proc):
        t0, last = time.time(), None
        while proc.poll() is None and time.time() - t0 < LIMIT_S:
            rj = read(os.path.join(self.gdir, "agent", "run.json"))
            if rj:
                self.run_kind = rj.get("kind")
            p = read(os.path.join(self.gdir, "guide.json"))
            if p and (p["id"], p.get("why")) != last:
                last = (p["id"], p.get("why"))
                self.seen.append((p["line"], p.get("why") or ""))
                self.act(p)
            time.sleep(0.2)
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        p = read(os.path.join(self.gdir, "guide.json"))     # the last step, written just before the runner ended
        if p and (p["id"], p.get("why")) != last:
            self.seen.append((p["line"], p.get("why") or ""))


def one_run(mode):
    import dry_run
    t = tempfile.mkdtemp(prefix="optimizer-guided-")
    env, before = dry_run.prepare(t)
    if mode == "no_places":                    # a game with no named places: tuned wherever the person stands
        for n in os.listdir(env["OPTIMIZER_PRETEND_SAVES"]):
            os.remove(os.path.join(env["OPTIMIZER_PRETEND_SAVES"], n))
        before = {}
    env.update({"OPTIMIZER_PRETEND_LIVE": "1", "OPTIMIZER_GUIDED_MEASURE_S": "1.5"})
    os.environ.update(env)
    g = os.path.join(t, "optimizer", "pretend")
    proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "runner", "guided.py"), "pretend", "--target", "72"],
                            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    person = Person(g, mode)
    person.play(proc)
    out = proc.stdout.read()
    if person.running():                           # the person closes their game at the end
        person.close_game()
    tour = read(os.path.join(g, "tour.json")) or {}
    box_log = open(os.path.join(g, "toolbox.log"), encoding="utf-8").read() if os.path.isfile(
        os.path.join(g, "toolbox.log")) else ""
    return dict(t=t, env=env, before=before, g=g, code=proc.returncode, out=out, tour=tour, log=box_log,
                person=person)


def stop_while_running():
    """Stop pressed while the person's game runs: the runner ends, the game is left running, the step is cleared,
    and the person is told to close the game and press Undo (files are put back only with the game closed)."""
    import dry_run
    t = tempfile.mkdtemp(prefix="optimizer-guided-stop-")
    env, _ = dry_run.prepare(t)
    env.update({"OPTIMIZER_PRETEND_LIVE": "1", "OPTIMIZER_GUIDED_MEASURE_S": "1.5"})
    os.environ.update(env)
    g = os.path.join(t, "optimizer", "pretend")
    proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "runner", "guided.py"), "pretend", "--target", "72"],
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    person = Person(g)
    for _ in range(300):
        p = read(os.path.join(g, "guide.json"))
        if p and p["line"].startswith("Start the game"):
            break
        time.sleep(0.2)
    person.start_game()
    time.sleep(1)
    r = subprocess.run([sys.executable, os.path.join(ROOT, "runner", "run.py"), "pretend", "--stop"], env=env,
                       capture_output=True, text=True, timeout=120)
    ended = proc.wait(timeout=30) is not None
    still = person.running()
    cleared = not os.path.exists(os.path.join(g, "guide.json"))
    if still:
        person.close_game()
    ok = True
    for c, what in ((ended, "Stop ends the guided runner"), (still, "Stop leaves the person's game running"),
                    (cleared, "Stop clears the step from the window"),
                    ("Undo" in r.stdout and "close the game" in r.stdout.lower(),
                     f"Stop says to close the game, then press Undo ({r.stdout.strip()[:160]!r})")):
        check(c, what)
        ok = ok and c
    return ok


def main():
    r = one_run("normal")
    p = r["person"]
    check(r["code"] == 0 and r["tour"].get("phase") == "done",
          f"the guided tour ended done (exit {r['code']}, phase {r['tour'].get('phase')}) {r['out'][-300:]}")
    check(p.refused_done, "DONE before the game drew was refused, the reason on the why line")
    closes = [l for l, _ in p.seen if l.startswith("Close the game")]
    check(not closes or p.refused_closed, "CLOSED while the game still ran was refused (whenever closing was asked)")
    check(bool(closes) == bool(r["tour"].get("applied")) or not closes,
          f"closing was asked only when a setting file needed writing ({len(closes)} close step(s), "
          f"written: {r['tour'].get('applied')})")
    check("WHERE IT STARTED" in (open(os.path.join(r["g"], "result.txt"), encoding="utf-8").read()
                                 if os.path.isfile(os.path.join(r["g"], "result.txt")) else ""), "the result is written")
    check(sha_dir(r["env"]["OPTIMIZER_PRETEND_SAVES"]) == r["before"], "every save untouched")
    check("taskkill" not in r["log"].lower(), "nothing was killed")
    check(r["log"].count("tool: launch_game") == getattr(p, "start_presses", 0) and "tool: quit_game" not in r["log"],
          "the game was only started by the person's button, and the runner never closed it")
    check(p.seen and p.seen[0][1].startswith("about ") and "game start" in p.seen[0][1],
          f"the first prompt says how many game starts to expect ({p.seen[0][1] if p.seen else ''!r})")
    check(any(l.startswith("Stand still") and "measuring" in l for l, _ in p.seen), "a measuring step was shown")
    check(p.seen and p.seen[-1][0].startswith("All done"), "the last prompt says all done")
    check(p.run_kind == "guided", "while it runs, the run says it is guided (for Stop)")
    check("starting" in getattr(p, "start_said", ""), f"the start button's command starts the game ({getattr(p, 'start_said', '')[:120]!r})")

    r = one_run("close_while_measuring")
    p = r["person"]
    check(p.closed_mid_measure, "the person closed the game while it was measuring")
    starts = [l for l, _ in p.seen if l.startswith("Start the game")]
    check(r["code"] == 0 and r["tour"].get("phase") == "done" and len(starts) >= 2,
          f"the tour asked to start the game again and still ended done (exit {r['code']}, {len(starts)} start prompts)")

    r = one_run("skip_first")
    p = r["person"]
    spots = (r["tour"].get("spots") or {})
    skipped = [s for s in spots.values() if s.get("status") == "unreachable"]
    check(p.skipped and skipped, "Skip this place: that place is left out")
    check(r["code"] == 0 and r["tour"].get("phase") == "done", f"the tour still ended done (exit {r['code']})")
    r = one_run("no_places")
    p = r["person"]
    check(r["code"] == 0 and r["tour"].get("phase") == "done",
          f"no named places: the tour still runs and ends done (exit {r['code']}) {r['out'][-200:]}")
    check(any("go where you want it tuned" in l for l, _ in p.seen), "no named places: the person is asked to go where they want it tuned")
    from engine import spots as SP
    check(not SP.active("pretend"), "the 'where you are' place does not stay on the list for later runs")
    r = one_run("frozen")
    p = r["person"]
    starts = [l for l, _ in p.seen if l.startswith("Start the game")]
    thrown = [w for l, w in p.seen if l.startswith("Close the game") and "thrown away" in w]
    check(p.froze is not None, "the person pressed Frozen / crashed while it measured")
    check(thrown, f"it asked to close the game, saying the readings were thrown away ({p.seen[-6:]!r})")
    check(r["code"] == 0 and r["tour"].get("phase") == "done" and len(starts) >= 2,
          f"it started over from a new game start and ended done (exit {r['code']}, {len(starts)} start prompts)")
    check(r["tour"].get("start_overs") == 1, f"the new tour counts one start-over ({r['tour'].get('start_overs')})")
    old_tour = os.path.join(r["g"], "tours", str(p.froze))
    check(not os.path.isfile(os.path.join(old_tour, "result.txt")), "the thrown-away tour left no result")
    check(not os.path.exists(os.path.join(r["g"], "guide-frozen.json")), "the press is cleared once handled")
    stop_while_running()
    print("guided_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
