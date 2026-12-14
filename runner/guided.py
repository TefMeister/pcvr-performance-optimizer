#!/usr/bin/env python3
"""guided.py - PCVR Performance Optimizer's guided mode: the person at the controls (OPT-070, Tefa 2026-12-12: "only
user at the controls, no robot or o-matic. optimizer must stay on top all the time, user then follows instructions
like - start game and get into level, then press button "DONE" and app goes through the settings, then asks the user
to close the game - when closed press "CLOSED" and so on, walk the user through every step").

The tour decides every step as before (next_step). Where the robot used to start the game, walk its menus or close it,
this runner shows the person a step in the window and waits for its button: DONE (accepted only when the game is
drawing to the headset), CLOSED (accepted only when the game has gone), or Skip this place. It never starts, closes or
kills the game, and never touches a save: the person loads their own.

Frozen / crashed (OPT-073, Tefa 2026-12-12: "so it knows that the data is void and has to be measured again from the
start of the game"): pressed at any step, the run's readings are thrown away; the person closes the game (Task Manager
if it will not close), every file is put back as it was, and the tour starts over from the first game start.

    python runner/guided.py <pack> [--target 90] [--headset-profile quest3] [--headset]
    python runner/guided.py <pack> --start-game [--headset-profile quest3]
                                    the window's "Start the game (pretend headset)" button: starts the game with the
                                    pretend headset named for this start only (and its headset profile); the person
                                    does everything else (the design's one launch helper, pressed by the person)
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from engine import guide as GD  # noqa: E402
from engine import seen as SE  # noqa: E402
from engine import spots as SP  # noqa: E402
from engine import tour as T  # noqa: E402
from engine import settings as C  # noqa: E402
from toolbox import tools  # noqa: E402

MAX_STEPS = 600                 # a tour that has not ended after this many steps stops (it never loops for ever)
START = "Start the game and go to {place}. Press DONE when you are standing there."
START_ANY = "Start the game and go where you want it tuned. Press DONE when you are standing there."
STAY = "Keep playing: go back to where you tuned it (or stay there). Press DONE when you are standing there."
CLOSE = "Close the game. Press CLOSED when it is closed."
SETTLE = "Stand still and don't touch anything: letting the frame rate settle."
MEASURE = "Stand still and don't touch anything: measuring, {s:.0f} s."
DONE_ALL = "All done: the result is in the window. The game is yours again."
FROZEN_CLOSE = "Close the game (if it will not close, end it in Task Manager). Press CLOSED when it is gone."
FROZEN_WHY = ("Frozen or crashed: this run's readings were thrown away. Every file goes back as it was, "
              "and it starts over from the first game start.")
MAX_START_OVERS = 3             # Frozen / crashed more often than this: the run stops (the game is not stable here)
HERE_LABEL = "where you are"          # the one place of a game with no named places (struck again at the end)


class Frozen(Exception):
    """Frozen / crashed was pressed: the step in hand is dropped and the run starts over."""


class Guided:
    def __init__(self, pack_name, target=None, profile=None, headset=False):
        self.box = tools.Box(pack_name, target=target, profile=profile)
        self.headset = headset
        self.game = self.box.game
        d = os.path.join(C.game_dir(self.game), "agent")
        os.makedirs(d, exist_ok=True)
        self.logf = open(os.path.join(d, "guided.log"), "a", encoding="utf-8")
        self.log(f"==== {time.strftime('%Y-%m-%d %H:%M:%S')} guided run of {pack_name}")
        self.first = True
        self.here = None
        self.frozen_after = time.time()     # a Frozen / crashed press later than this is not handled yet
        self.overs = 0                      # start-overs so far
        self.closing_frozen = False
        self.reader_late = False            # the game was already running when the reader went in

    def log(self, text):
        self.logf.write(text + "\n")
        self.logf.flush()

    def call(self, name, **args):
        res, err = tools.call(self.box, name, args)
        self.log(f"{name} {args} -> {'REFUSED ' if err else ''}{res.get('say', '')[:300]}")
        return res, err

    def stopped(self):
        """Stop was pressed: the window's Stop ends this process; a tour marked stopped ends the wait too."""
        try:
            return T.load(self.game).get("phase") in ("stopped", "undone")
        except SystemExit:
            return False

    def starts_expected(self):
        places = len(SP.active(self.game)) or 1
        knobs = (self.box.pack.get("settings") or {}).get("knobs") or []
        restart = sum(1 for k in knobs if k.get("restart"))
        n = 1 + places * restart
        return f"about {n} game start{'s' if n != 1 else ''} for this game"

    def frozen(self):
        return not self.closing_frozen and GD.frozen(self.game, self.frozen_after)

    def check_frozen(self):
        if self.frozen():
            raise Frozen()

    def prompt(self, line, buttons, check, why=""):
        if self.first and not why:
            why, self.first = self.starts_expected(), False
        pid = GD.ask(self.game, line, why, buttons)
        self.log(f"asked: {line} {buttons}")
        b = GD.wait(self.game, pid, check=check, stop_check=lambda: self.stopped() or self.frozen())
        self.log(f"answer: {b}")
        if b is None:
            self.check_frozen()
        return b

    def start_over(self):
        """Frozen / crashed: readings thrown away, the game closed by the person, every file back, a new tour.
        Returns False when the run must end (stopped, or frozen too often)."""
        self.frozen_after = time.time()
        GD.clear_frozen(self.game)
        self.overs += 1
        self.log(f"Frozen / crashed pressed (start-over {self.overs}): the readings of tour "
                 f"{T.load(self.game).get('stamp')} are thrown away")
        if self.overs > MAX_START_OVERS:
            self.end(1, f"the game froze or crashed {self.overs} times: it does not run steadily enough to measure")
            return False
        if self.box._running():
            self.closing_frozen = True
            try:
                b = self.prompt(FROZEN_CLOSE, ["CLOSED"], lambda b: GD.closed(self.box.exe), why=FROZEN_WHY)
            finally:
                self.closing_frozen = False
            if b is None:
                return False
        from engine import finish as F
        for line in F.undo(self.game):
            self.log("put back: " + line)
        res, _ = self.call("spots_find")
        if not res.get("spots"):
            self.end(1, "no place to measure")
            return False
        tour = T.load(self.game)
        tour["start_overs"] = self.overs
        T.save(self.game, tour)
        self.frozen_after = time.time()
        GD.clear_frozen(self.game)
        return True

    def ask_closed(self):
        if not self.box._running():
            self.reader_late = False
            return True
        ok = self.prompt(CLOSE, ["CLOSED"], lambda b: GD.closed(self.box.exe)) is not None
        if ok:
            self.reader_late = False        # the next start loads the reader
        return ok

    def ask_started(self):
        """True = standing at the place; 'skip' = skip it; None = stopped."""
        tour = T.load(self.game)
        place = (SP.get(self.game, tour.get("at")) or {}).get("label") if tour.get("at") else None
        line = START.format(place=place) if place and place != HERE_LABEL else START_ANY
        if self.box._running():             # F-424: the game is still up (no restart needed): never "start the game"
            line = STAY
        b = self.prompt(line, ["DONE", "Skip this place"],
                        lambda b: None if b == "Skip this place" else (GD.frames_fresh(self.box.exe)
                                                                       or self.not_in_play()))
        if b is None:
            return None
        return "skip" if b == "Skip this place" else True

    def not_in_play(self):
        """None when the person is in play (or the game has no reader), else why DONE waits (F-420: DONE was taken at
        the title screen). A game started before the reader went in never loads it: then frames alone decide."""
        if self.box._running() and self.reader_late:
            return None
        if SE.in_play(self.box.pack, self.box.exe) is False:
            return ("you are not in play yet (title screen, main menu or still loading): load your save, "
                    "then press DONE where you want it tuned")
        return None

    def say(self, line):
        GD.say(self.game, line)
        self.log(f"said: {line}")

    def end(self, code, why=None):
        if why:
            self.call("stop", why=why)
            self.call("result")
            self.say("Stopped: " + why)
        return code

    def reach(self, st):
        if self.box._running() and st.get("restart") and not self.ask_closed():
            return False
        got = self.ask_started()
        if got is None:
            return False
        if got == "skip":
            T.skipped(self.game)
            self.log("skipped by the person")
            return True
        self.call("spot_arrived")
        return True

    def run(self):
        res, _ = self.call("preflight", headset=self.headset)
        if not res.get("ok"):
            return self.end(1, res.get("say", "not ready"))
        # the person picks the place (Tefa 2026-12-14): named saves and the pack's places are never visited here
        for old in SP.active(self.game):        # a run that was cut off left its "where you are": one place per run
            SP.strike(self.game, old["id"])      # (2026-12-14: a leftover made Tefa's run measure one spot twice)
        self.here = SP.add(self.game, HERE_LABEL, "here", None)
        self.reader_late = self.box._running()
        res, _ = self.call("spots_find")
        if not res.get("spots"):
            return self.end(1, "no place to measure")
        for _ in range(MAX_STEPS):
            if self.stopped():
                return 1
            try:
                self.check_frozen()
                code = self.step()
            except Frozen:
                if not self.start_over():
                    return 1
                continue
            if code is not None:
                return code
        return self.end(1, f"no end after {MAX_STEPS} steps")

    def step(self):
        """One step of the tour; None = go on, else the run's exit code."""
        st, err = self.call("next_step")
        if err:
            return self.end(1, "the tour could not say its next step: " + st.get("say", ""))
        do = st.get("do")
        if do == "reach":
            if not self.reach(st):
                return 1
        elif do == "settle_wait":
            self.say(SETTLE)
            self.call("settle_wait")
        elif do == "look_and_measure":
            self.say(MEASURE.format(s=C.GUIDED_MEASURE_S))
            r, err = self.call("look_and_measure", still=True)
            self.check_frozen()                     # pressed while it measured: this reading is not used
            if err or not self.box._running():
                self.call("report_crash")           # closed or crashed meanwhile: the tour asks to start again
        elif do == "set":
            r, err = self.call("setting_set", knob=st["knob"], to=st["to"])
            if err and "quit_game first" in r.get("say", ""):
                if not self.ask_closed():
                    return 1
                r, err = self.call("setting_set", knob=st["knob"], to=st["to"])
            if err:
                return self.end(1, "a setting could not be changed: " + r.get("say", ""))
        elif do == "godmode":
            _, err = self.call("godmode")               # the game's console, when the pack has one
            if err:
                T.godmode_on(self.game)                 # not reachable: the tour goes on without it
                self.log("god mode could not be switched on: measured without it")
        elif do == "connector_cost":
            self.call("connector_cost")
        elif do == "apply_all":
            from engine import finish as F
            if F.needs_write(self.game) and not self.ask_closed():     # nothing changed: no need to close
                return 1
            r, err = self.call("apply_all")
            if err:
                return self.end(1, "the settings could not be written: " + r.get("say", ""))
        elif do == "finish":
            self.call("result")
            self.say(DONE_ALL)
            return 0
        elif do == "stop":
            return self.end(1, st.get("say", "a stop rule fired"))
        else:
            return self.end(1, f"a step guided mode does not know: {do}")
        return None


def _opt(argv, name):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None


def start_hands(box):
    """OPT-072: the pretend hands held forward (toolbox/hands.py) while this game runs; only where the launch switches
    VR Bench on (its hand file is what holds them), and never in tests' real VR Bench file."""
    if not (box.pack.get("launch") or {}).get("vrbench") or os.environ.get("OPTIMIZER_FAKE_VRBENCH"):
        return False
    import subprocess
    # F-422: CREATE_NO_WINDOW (hidden console), never DETACHED_PROCESS: a console-less keeper made every tasklist check
    # it ran open a console window of its own (Tefa: "blck window keeppoppng up")
    kw = {"creationflags": 0x08000000 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
    subprocess.Popen([sys.executable, os.path.join(os.path.dirname(HERE), "toolbox", "hands.py"), box.pack["name"]],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
    return True


def start_game(pack_name, profile=None):
    box = tools.Box(pack_name, profile=profile)
    res, err = tools.call(box, "launch_game", {"headset": False})
    print(("could not start the game: " if err else "") + res.get("say", ""))
    if not err and res.get("launched") and start_hands(box):
        print("the pretend hands are held forward while the game runs")
    return 1 if err or not res.get("launched") else 0


def main(argv):
    os.environ[SP.GUIDED_ENV] = "1"
    if not argv or argv[0].startswith("-"):
        print(__doc__.strip())
        return 2
    if "--start-game" in argv:
        return start_game(argv[0], _opt(argv, "--headset-profile"))
    g = Guided(argv[0], target=_opt(argv, "--target"), profile=_opt(argv, "--headset-profile"),
               headset="--headset" in argv)
    run_file = os.path.join(C.game_dir(g.game), "agent", "run.json")
    with open(run_file, "w", encoding="utf-8") as f:
        json.dump({"pid": os.getpid(), "agent": "guided", "kind": "guided", "headset": g.headset,
                   "started": time.time()}, f)
    try:
        return g.run()
    finally:
        if g.here:
            SP.strike(g.game, g.here)            # a later robot or AI run never tries to "reach" it
        try:
            os.remove(run_file)
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
