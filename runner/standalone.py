#!/usr/bin/env python3
"""standalone.py - PCVR Performance Optimizer with NO AI (OPT-038 / OPT-050, Tefa 2026-12-12: "make it into a standalone
app this way, that doesn't require AI to operate at all"; "VR games, meant to be run alongside OpenXR simulator").

The toolbox's step machine already decides every step of a tour; what an AI adds is walking a game's menus and
handling surprises. This runner walks a pack's way into play by fixed rules and stops safely at anything it does not
know, so it runs packs whose way into play is fully scripted ("standalone": no connector call it needs, no free-form
judgement). It drives the same toolbox the AI drives, with the same safety rules inside the tools.

    python runner/standalone.py <pack> [--target 90] [--headset-profile quest3] [--headset]
    python runner/standalone.py <pack> --check        can this pack run with no AI? (and why not)

to_play steps it walks: wait (seconds), vr_press, wait_log (the game's own log), snapshot, and loop {"max", "until_log",
"steps"} (the steps in order, again and again, until the log says until_log; after max rounds: stop). A connector_call,
key or route step needs the AI unless it says "optional": true (a check the AI makes; the runner skips it).
Progress goes to the window like an AI run's; the log of what it did is <game>/agent/standalone.log.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from engine import pack as P  # noqa: E402
from engine import settings as C  # noqa: E402
from toolbox import tools  # noqa: E402

RUNNABLE = ("wait", "vr_press", "wait_log", "snapshot", "loop")
NEEDS_AI = ("connector_call", "key", "route", "vr_trigger")
MAX_LAUNCH_FAILS = 3
MAX_STEPS = 600                 # a tour that has not ended after this many steps stops (it never loops for ever)


def problems(pack):
    """Why this pack cannot run with no AI ([] = it can)."""
    out = []

    def walk(steps, where):
        for s in steps or []:
            do = s.get("do")
            if do == "loop":
                if not s.get("until_log") or not s.get("max"):
                    out.append(f"{where}: a loop needs until_log and max")
                walk(s.get("steps"), where + " (loop)")
            elif do in NEEDS_AI and not s.get("optional"):
                out.append(f"{where}: a '{do}' step needs the AI (its connector): {s.get('say', '')[:80]}")
            elif do not in RUNNABLE + NEEDS_AI:
                out.append(f"{where}: a '{do}' step is not known to the standalone runner")
    to_play = pack.get("to_play")
    if isinstance(to_play, str):
        out.append("its way into play is a menu route name (needs a route player): not standalone yet")
    else:
        walk(to_play, "to_play")
    sf = pack.get("spots_find") or {}
    if sf.get("reach") == "agent_call" or sf.get("level_reach") == "agent_call":
        out.append("its spots are reached by a connector call the AI makes")
    if (pack.get("godmode") or {}).get("agent_call"):
        out.append("its god mode is a connector call")
    return out


class Run:
    def __init__(self, pack_name, target=None, profile=None, headset=False):
        self.box = tools.Box(pack_name, target=target, profile=profile)
        self.headset = headset
        self.game = self.box.game
        d = os.path.join(C.game_dir(self.game), "agent")
        os.makedirs(d, exist_ok=True)
        self.logf = open(os.path.join(d, "standalone.log"), "a", encoding="utf-8")
        self.log(f"==== {time.strftime('%Y-%m-%d %H:%M:%S')} standalone run of {pack_name}")

    def log(self, text):
        self.logf.write(text + "\n")
        self.logf.flush()

    def call(self, name, **args):
        res, err = tools.call(self.box, name, args)
        self.log(f"{name} {args} -> {'REFUSED ' if err else ''}{res.get('say', '')[:300]}")
        return res, err

    def progress(self, doing):
        self.call("progress", doing=doing)

    def stop(self, why):
        self.call("stop", why=why)
        self.call("result")
        return 1

    # ---- the way into play -----------------------------------------------------------------------------------------
    def wait(self, seconds):
        left = float(seconds)
        while left > 0:
            s = min(left, tools.WAIT_MAX_S)
            res, _ = self.call("wait", seconds=s)
            if not res.get("running", True):
                return False
            left -= s
        return True

    def steps(self, steps, until=None):
        """True when the steps were walked (and, in a loop, the until text was seen); False = stop."""
        for s in steps or []:
            do = s.get("do")
            if do == "wait":
                if not self.wait(s.get("seconds", 5)):
                    return False
            elif do == "vr_press":
                _, err = self.call("vr_press", button=s["button"], seconds=s.get("seconds", 0.2),
                                   hand=s.get("hand", "right"))
                if err:
                    return False
            elif do == "wait_log":
                left = float(s.get("seconds", 5))
                found = False
                while left > 0 and not found:
                    res, err = self.call("wait_log", text=s["text"], seconds=min(left, tools.WAIT_MAX_S))
                    if err:
                        return False
                    found = res.get("found")
                    left -= tools.WAIT_MAX_S
            elif do == "snapshot":
                self.call("snapshot", label=s.get("label", "key point"))
            elif do == "loop":
                for n in range(int(s["max"])):
                    r = self.steps(s.get("steps"), until=s["until_log"])
                    if r == "found":
                        break
                    if r is False:
                        return False
                else:
                    self.log(f"loop: '{s['until_log']}' never seen after {s['max']} rounds")
                    return False
            elif s.get("optional"):
                self.log(f"skipped (a check the AI would make): {do} {s.get('say', '')[:80]}")
            else:
                return False
            if until:
                res, _ = self.call("wait_log", text=until, seconds=0.5)
                if res.get("found"):
                    return "found"
        return True

    def reach(self, st):
        if st.get("restart") and self.box._running():
            self.call("quit_game")
        res, err = self.call("spot_reach")
        if err and "quit_game first" in res.get("say", ""):
            self.call("quit_game")
            res, err = self.call("spot_reach")
        if err:
            return "the spot could not be readied: " + res.get("say", "")
        if res.get("call"):
            return "this spot needs a connector call (the AI)"
        if res.get("already_here"):
            self.call("spot_arrived")
            return None
        if not self.box._running():
            fails = 0
            while True:
                r, err = self.call("launch_game", headset=self.headset)
                if not err and r.get("launched"):
                    break
                fails += 1
                self.call("game_state")
                if err or fails >= MAX_LAUNCH_FAILS:
                    return "the game did not start" + (f": {r.get('say')}" if err else " (three failed launches)")
            walked = self.steps(self.box.pack.get("to_play"))
            if walked is False:
                st_res, _ = self.call("game_state")
                if not st_res.get("running"):
                    self.call("report_crash")
                    return None                       # the tour retries the spot, then moves on
                return "the way into play did not go as the pack says (a screen it did not expect?)"
        self.call("spot_arrived")
        return None

    # ---- the job ---------------------------------------------------------------------------------------------------
    def run(self):
        self.progress("checking everything is in place")
        res, _ = self.call("preflight", headset=self.headset)
        if not res.get("ok"):
            return self.stop(res.get("say", "not ready"))
        res, _ = self.call("spots_find")
        if not res.get("spots"):
            return self.stop("no spot to visit")
        for _ in range(MAX_STEPS):
            st, err = self.call("next_step")
            if err:
                return self.stop("the tour could not say its next step: " + st.get("say", ""))
            do = st.get("do")
            if do == "reach":
                self.progress(st.get("say", "going to a spot"))
                why = self.reach(st)
                if why:
                    return self.stop(why)
            elif do == "settle_wait":
                self.call("settle_wait")
            elif do == "godmode":
                self.call("godmode")
            elif do == "look_and_measure":
                self.progress("looking around and measuring")
                r, err = self.call("look_and_measure")
                if err:
                    st_res, _ = self.call("game_state")
                    if not st_res.get("running"):
                        self.call("report_crash")
                    else:
                        return self.stop("the measure did not work: " + r.get("say", ""))
            elif do == "set":
                self.progress(st.get("say", "changing a setting"))
                r, err = self.call("setting_set", knob=st["knob"], to=st["to"])
                if err and "quit_game first" in r.get("say", ""):
                    self.call("quit_game")
                    r, err = self.call("setting_set", knob=st["knob"], to=st["to"])
                if err:
                    return self.stop("a setting could not be changed: " + r.get("say", ""))
            elif do == "connector_cost":
                self.call("connector_cost")
            elif do == "apply_all":
                if self.box._running():
                    self.call("quit_game")
                self.call("apply_all")
            elif do == "finish":
                if self.box._running():
                    self.call("quit_game")
                self.call("result")
                self.progress("done")
                return 0
            elif do == "stop":
                return self.stop(st.get("say", "a stop rule fired"))
            else:
                return self.stop(f"a step the standalone runner does not know: {do}")
        return self.stop(f"no end after {MAX_STEPS} steps")


def _opt(argv, name):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__.strip())
        return 2
    pack = P.load(argv[0])
    probs = problems(pack)
    if "--check" in argv:
        print("runs with no AI" if not probs else "needs the AI: " + "; ".join(probs))
        return 0 if not probs else 1
    if probs:
        print("this pack cannot run with no AI yet: " + "; ".join(probs))
        return 2
    r = Run(argv[0], target=_opt(argv, "--target"), profile=_opt(argv, "--headset-profile"), headset="--headset" in argv)
    return r.run()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
