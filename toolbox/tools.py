"""tools.py - the toolbox's tools: one per step of the job (job/job.md), each a thin call into the engine, each
returning {"say": <plain words>, ...numbers}. The rules that protect the PC live here, not in the AI's judgement:
  - launch_game refuses without a passing preflight, without the VR files, while a session holds the game, while a
    save swap is still in force from a stop, or while the game already runs;
  - spot_reach of a save slot refuses while the game runs;
  - setting_set sends a change live only to a setting marked safe live, and writes a restart-only one only with the
    game closed;
  - godmode only with the pack's own route, once per spot;
  - quit_game uses the game's own quit and never kills;
  - apply_all only with the game closed.
A refusal comes back as an error result with the reason in "say": the job file says what to do with each.
"""
import json
import os
import time

from engine import finish as F
from engine import knobs as K
from engine import pack as P
from engine import read as R
from engine import seen as SE
from engine import settings as C
from engine import spots as SP
from engine import tour as T
from engine import look as L
from toolbox import game as G


class Refused(Exception):
    pass


class Box:
    def __init__(self, pack_name, target=None, profile=None):
        self.pack = P.load(pack_name)
        self.profile = profile                  # the headset this run is tuned for (OPT-037), or None
        self.target = C.target_hz(target) if target is not None else None     # the refresh rate picked for this run
        self.game = self.pack["name"]
        self.exe = P.exe_path(self.pack) or self.pack["exe"]
        self.startup = self._restore_swap_first()

    # ---- small helpers -----------------------------------------------------------------------------------------
    def _running(self):
        return C.game_running(self.exe)

    def _tour(self):
        try:
            return T.load(self.game)
        except SystemExit:
            return None

    def _knob(self, kid):
        tour = self._tour() or {}
        for k in list((self.pack.get("settings") or {}).get("knobs", [])) + list(tour.get("knobs") or []):
            if k["id"] == kid:                  # the tour's own too (the runtime choice a headset run adds)
                return k
        raise Refused(f"there is no setting '{kid}' in this game's pack")

    def _restore_swap_first(self):
        """At the toolbox's start: a save swap left in force (a stop, a crash) is put back before anything else."""
        if not G.has_swap(self.pack) or not G.swap_in_force(self.pack):
            return None
        if self._running():
            return ("a save swap is still in force and the game is running: quit_game first, the saves are put back "
                    "as soon as it has closed")
        ok, said = G.swap_end(self.pack)
        G.log(self.game, f"startup: a swap was in force; put back: {ok} ({said})")
        return ("a save swap was still in force from the last run: every save was put back first (" + said + ")"
                if ok else "a save swap is in force and could NOT be put back: " + said)

    def _after_quit(self):
        """Once the game has closed: any save swap is put back at once (saves are out of place only while it runs)."""
        if G.has_swap(self.pack) and G.swap_in_force(self.pack):
            ok, said = G.swap_end(self.pack)
            return said if ok else "the saves could NOT be put back: " + said
        return None

    # ---- the tools ---------------------------------------------------------------------------------------------
    def preflight(self, headset=False):
        problems, notes = list(P.check(self.pack)), []
        exe = P.exe_path(self.pack)
        if not exe:
            problems.append("the game is not found on this PC")
        where = G.launcher(self.pack, headset)
        if not where:
            problems.append(f"the launcher ({self.pack.get('launch', {}).get('program')}) is not found")
        else:
            miss = G.missing_vr_files(self.pack, where)
            if miss:
                problems.append("the VR files are not beside the launcher: " + ", ".join(miss))
        who = G.claimed_by(self.pack)
        if who:
            problems.append(f"the game is held by {who}: PCVR Performance Optimizer waits until it is let go")
        problems += self._meter_on()
        tgt = self.target or float(self.pack.get("target", C.DEFAULT_TARGET_FPS))
        notes.append(f"the target: {tgt:g} frames a second" + (" (picked for this run)" if self.target else ""))
        if self.profile:
            from engine import headsets as H
            hp = H.get(self.profile)
            notes.append(f"tuned for a {hp['label']} ({hp['per_eye'][0]} x {hp['per_eye'][1]} per eye)"
                         + ("" if headset else "; the pretend headset is set to it for this run, and put back after"))
        if headset:
            notes.append("you wear the headset for this run")
        elif "--sim" in (self.pack.get("launch") or {}).get("args", []):
            notes.append("the pretend headset is started by the game's launcher (--sim)")
        else:
            notes.append("the pretend headset: start the OpenXR Simulator as the active runtime before launching")
        notes.append(f"the pretend headset's picture size ({self.pack['picture']['w']} x {self.pack['picture']['h']}) "
                     "is not set by PCVR Performance Optimizer yet: it measures at the size the simulator is set to")
        notes.append("the collector: Lanes shelves the meter's files by itself when Lanes is installed")
        guesses = self.pack.get("unchecked") or []
        if self.pack.get("draft"):
            notes.append(f"this is a DRAFT pack (an AI drafted it from the game's notes): {len(guesses)} line(s) are "
                         "guesses a person has not checked yet; the result says so")
        elif guesses:
            notes.append(f"{len(guesses)} line(s) of this pack are not yet seen working in the game (its 'unchecked' list)")
        t = self._tour()
        if t and t.get("phase") == "done" and t.get("applied") and not t.get("check_lines"):
            notes += F.check_applied(self.game)
        ok = not problems
        with open(os.path.join(C.game_dir(self.game), "preflight.json"), "w", encoding="utf-8") as f:
            json.dump({"ok": ok, "when": time.time(), "problems": problems, "headset": bool(headset)}, f)
        say = ("everything is in place" if ok else "NOT ready: " + "; ".join(problems))
        return {"ok": ok, "problems": problems, "notes": notes, "say": say}

    def _preflight_headset(self):
        try:
            with open(os.path.join(C.game_dir(self.game), "preflight.json"), encoding="utf-8") as f:
                return bool(json.load(f).get("headset"))
        except (OSError, ValueError):
            return False

    def _meter_on(self):
        from engine import cli
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.cmd_meter(["on", self.exe])
        return [] if code == 0 else ["the frame meter: " + out.getvalue().strip()]

    def launch_game(self, headset=False):
        try:
            with open(os.path.join(C.game_dir(self.game), "preflight.json"), encoding="utf-8") as f:
                pre = json.load(f)
        except (OSError, ValueError):
            pre = {"ok": False, "when": 0, "problems": ["no preflight yet"]}
        who = G.claimed_by(self.pack)
        if who:
            raise Refused(f"the game is held by {who}: not launched")
        if not pre["ok"] or time.time() - pre["when"] > C.PREFLIGHT_FRESH_S:
            raise Refused("run preflight first (and fix what it says): " + "; ".join(pre.get("problems") or []))
        where = G.launcher(self.pack, headset)
        miss = G.missing_vr_files(self.pack, where) if where else ["the launcher"]
        if miss:
            raise Refused("the VR files are not beside the launcher: " + ", ".join(miss) + ". Not launched")
        if self._running():
            raise Refused("the game is already running")
        if self.startup and "could NOT" in self.startup:
            raise Refused(self.startup)
        closed = G.close_crash_reporters(self.pack)      # F-038/F-046: a reporter left up blocks the next start
        t = self._tour()
        if t is not None and bool(t.get("headset")) != bool(headset):
            T.set_headset(self.game, headset)               # F-037: the result says which headset it measured with
        if self.profile and not headset:
            from engine import headsets as H
            tgt = (t or {}).get("target") or self.target or C.DEFAULT_TARGET_FPS
            G.log(self.game, "launch: " + H.sim_apply(self.game, self.profile, tgt))
        extra = {}                              # OPT-034: a launch choice (the OpenXR runtime) goes to this start only
        for k in (t or {}).get("knobs") or []:
            i = (t.get("levels") or {}).get(k["id"])
            if k.get("kind") == "launch_choice" and i is not None:
                extra[k["env"]] = k["values"][str(k["steps"][i])]
        try:
            G.launch(self.pack, where, headset, extra)
        except RuntimeError as e:
            raise Refused(str(e))
        up = G.wait_running(self.pack, True, C.LAUNCH_WAIT_S)
        say = ("the game is starting: walk to_play, then spot_arrived" if up
               else "the game did not start (a failed launch)")
        if closed:
            say = f"closed {closed} crash reporter window(s) left from an earlier crash first; " + say
        return {"launched": up, "say": say, "to_play": self.pack.get("to_play")}

    def quit_game(self):
        ok, said = G.quit_game(self.pack)
        back = self._after_quit() if ok else None
        if not ok:
            raise Refused(said)
        if self._tour():
            T.left(self.game)
        return {"closed": True, "say": said + (f"; {back}" if back else "")}

    def game_state(self):
        running = self._running()
        crash = G.crash_seen(self.pack) if not running else None
        say = ("the game is running" if running else "the game is not running") + (
            f"; it crashed (the log says: {crash})" if crash else "")
        if self.startup:
            say += "; " + self.startup
        return {"running": running, "crashed": bool(crash), "connector": running and G.connector_up(self.pack),
                "say": say}

    def spots_find(self):
        build = None
        if os.path.isfile(self.exe):
            st = os.stat(self.exe)
            build = f"{st.st_size}-{int(st.st_mtime)}"
        tour = T.begin(self.game, self.pack, build=build, exe=self.exe, headset=self._preflight_headset(),
                       target=self.target, profile=self.profile)
        spots = SP.active(self.game)
        reader = SE.install(self.pack, self.exe, self.game)      # what the game really uses, checked at each start
        return {"spots": [{"id": s["id"], "label": s["label"]} for s in spots], "target": tour["target"],
                "say": f"{len(spots)} spot(s) to visit: " + ", ".join(s["label"] for s in spots)
                       + f"; the target is {tour['target']:g} frames a second" + (f"; {reader}" if reader else "")}

    def next_step(self):
        return T.next_step(self.game)

    def spot_reach(self):
        tour = T.load(self.game)
        if not tour.get("at"):
            raise Refused("there is no spot to reach now: call next_step")
        spot = SP.get(self.game, tour["at"])
        reach = spot["reach"]
        if (tour.get("here") == tour["at"] and self._running() and not tour.get("need_restart")
                and reach["kind"] in ("launch_env", "named_save", "save_slot", "agent_call")):
            return {"say": f"the game already stands at {spot['label']}: no restart needed. Now: spot_arrived",
                    "already_here": True}                # 2026-12-12: the final lap restarted for the spot it was at
        if reach["kind"] != "launch_env":
            G.set_launch_env(self.pack, {})          # a level jump is given only to the launch for its own spot
        if reach["kind"] == "launch_env":
            if self._running():
                raise Refused(f"{spot['label']} is opened by the game itself at its start: quit_game first")
            G.set_launch_env(self.pack, reach["value"])
            return {"say": f"{spot['label']} is set for the next start (the game opens it by itself). Now: launch_game, "
                           "walk to_play, spot_arrived", "to_play": self.pack.get("to_play")}
        if reach["kind"] == "agent_call":
            if not self._running():
                raise Refused("this spot is reached through the game's connector, with the game running: launch_game "
                              "and walk to_play first")
            call = reach["value"]
            return {"say": f"make exactly this call with the game's connector: {call.get('tool')} "
                           f"{json.dumps(call.get('args') or {})}; when it has loaded, spot_arrived"
                           + (f" ({call['say']})" if call.get("say") else ""),
                    "call": call}
        if reach["kind"] in ("save_slot", "named_save"):
            if self._running():
                raise Refused("a save slot is swapped in only with the game closed, and the game is running: "
                              "quit_game first")
            if G.swap_in_force(self.pack):          # the last spot's swap first: every save back, then this one
                ok, said = G.swap_end(self.pack)
                if not ok:
                    raise Refused("the last spot's saves could not be put back: " + said)
            ok, said = G.swap_start(self.pack, reach["value"])
            if not ok:
                raise Refused("the save swap did not work: " + said)
            return {"say": f"{spot['label']} is in place ({said}). Now: launch_game, walk to_play, spot_arrived",
                    "to_play": self.pack.get("to_play")}
        if reach["kind"] in ("console", "level_jump"):
            if not self._running():
                raise Refused("a console jump needs the game running: launch_game first")
            ok, said = G.console(self.game, str(reach["value"]), self.pack)
            if not ok:
                raise Refused(said)
            return {"say": f"sent '{reach['value']}': when it has loaded, spot_arrived"}
        raise Refused(f"a '{reach['kind']}' spot cannot be reached by PCVR Performance Optimizer yet")

    def _snap(self, label):
        """A snapshot at a key point (OPT-050); never stops the tour when the pretend headset gives no picture."""
        if os.environ.get("OPTIMIZER_NO_SNAPSHOT") or (self.game == "pretend" and not os.environ.get("OPTIMIZER_SNAPSHOT_PRETEND")):
            return ""                           # the tests' pretend game has no pretend headset to take a picture of
        from engine import snapshot as SN
        tour = self._tour() or {}
        try:
            path, said = SN.take(self.game, tour.get("stamp"), label, headset=bool(tour.get("headset")))
        except (OSError, ValueError) as e:
            path, said = None, f"no snapshot ({e})"
        G.log(self.game, said)
        return said

    def snapshot(self, label="key point"):
        """A picture of the pretend headset now, kept with the tour (to_play steps "do": "snapshot")."""
        return {"say": self._snap(str(label)[:60])}

    def spot_arrived(self, label=None):
        T.arrived(self.game, label)
        tour = T.load(self.game)
        snap = self._snap("in play at " + ((SP.get(self.game, tour["at"]) or {}).get("label") or tour["at"] or "spot"))
        sent = []
        for k in tour["knobs"]:                        # live-only values are lost at every start: send them again
            i = tour["levels"].get(k["id"])
            if i is not None and K.live_ok(k) and k.get("keep") is None:
                ok, _ = K.push_live(k, k["steps"][i], self.exe)
                sent.append(f"{k['label']} {k['steps'][i]}" + ("" if ok else " (not sent)"))
        taken = T.not_taken(self.game, SE.mismatches(self.pack, self.exe, tour["knobs"], tour["levels"]))
        return {"say": "arrived" + (f"; sent again: {', '.join(sent)}" if sent else "") + (f"; {snap}" if snap else "")
                       + (f"; not taken by the game: {'; '.join(taken)}" if taken else ""), "not_taken": taken}

    def settle_wait(self):
        tour = T.load(self.game)
        stem = os.path.splitext(os.path.basename(self.exe))[0]
        t0, need = time.time(), float(tour.get("settle") or 0)
        # Steady = the frame rate stopped moving (each live reading within SETTLE_FPS_SHARE of the one before), not
        # "no missed frames": the meter counts a miss against the headset's own period, so on a 90 Hz pretend headset
        # a game at 65 a second misses every few frames for good and the old test always ran the full SETTLE_MAX_S
        # (found 2026-11-21, the first SH2 run).
        steady_since, last_fps = None, None
        while time.time() - t0 < C.SETTLE_MAX_S:
            v = R.read_live(stem)
            fresh = v is not None and v.get("_age_s", 99) < 3
            fps = v.get("fps") if fresh else None
            if fps and last_fps and abs(fps - last_fps) <= C.SETTLE_FPS_SHARE * last_fps:
                steady_since = steady_since or time.time()
                if time.time() - steady_since >= need:
                    break
            elif fps:
                steady_since = None
            if fps:
                last_fps = fps
            time.sleep(0.25)
        T.settled(self.game)
        return {"say": f"steady after {time.time() - t0:.0f} s"}

    def look_and_measure(self, still=False):
        """still (guided mode, OPT-070): the person stands still while the meter measures GUIDED_MEASURE_S; no
        look-around (the person is at the controls)."""
        tour = T.load(self.game)
        if not self._running():
            raise Refused("the game is not running: report_crash if it crashed, else launch_game")
        lv = ",".join(f"{k['id']}={k['steps'][tour['levels'][k['id']]]}" for k in tour["knobs"] if k["id"] in tour["levels"])
        self._snap(f"measuring {tour['at']} {lv}")
        T.marker(self.game, "look_start")
        holder = {}

        def during():
            if still:
                time.sleep(C.GUIDED_MEASURE_S)
                holder["s"] = C.GUIDED_MEASURE_S
            else:
                holder["s"] = L.look_around(headset=tour.get("headset", False))
            return holder["s"]
        rows, gpu, why = R.measure_window(self.exe, None, during=during)
        T.marker(self.game, "look_end")
        live = R.read_live(os.path.splitext(os.path.basename(self.exe))[0]) or {}
        if live.get("system") or live.get("view_w"):            # what the run really saw (OPT-037)
            T.seen(self.game, live.get("system") or "", live.get("view_w") or 0, live.get("view_h") or 0)
        if why and not rows:
            raise Refused(why)
        v = T.measured(self.game, rows, gpu)
        last = T.load(self.game).get("last_measure") or {}      # THIS measure's numbers, never an earlier one's
        from engine import decide as D
        return {"verdict": v, "summary": last.get("summary"),
                "say": D.plain(last.get("summary"), gpu, v) if last else f"measured: {v['result']}"}

    def setting_set(self, knob, to):
        k = self._knob(knob)
        tour = T.load(self.game)
        if K.step_index(k, to) is None or str(to) not in [str(s) for s in k["steps"]]:
            raise Refused(f"'{to}' is not one of {k['label']}'s steps: {', '.join(map(str, k['steps']))}")
        if K.live_ok(k):
            if not self._running():
                raise Refused(f"{k['label']} is changed live, and the game is not running")
            ok, said = K.push_live(k, to, self.exe)
            if not ok:
                raise Refused(said)
            how = "changed live"
        else:
            if self._running():
                raise Refused(f"{k['label']} is not safe to change live: quit_game first, then set it")
            if k.get("kind") in ("live_cvar", "bridge_value"):
                raise Refused(f"{k['label']} lives only in the running game and is not safe live: it cannot be set")
            K.set_value(k, to, {"exe": tour["exe"]}, self.game)
            how = "written for the next start"
        T.changed(self.game, knob, to)
        return {"say": f"{k['label']} -> {K.shown(k, to)} ({how})"}

    def godmode(self):
        gm = self.pack.get("godmode")
        if not gm:
            raise Refused("this game's pack has no god mode")
        tour = T.load(self.game)
        if tour["spots"].get(tour["at"], {}).get("god"):
            raise Refused("god mode is already on at this spot")
        ok, said = G.console(self.game, gm["console"], self.pack)
        if not ok:
            raise Refused(said)
        T.godmode_on(self.game)
        return {"say": "god mode on"}

    def report_crash(self):
        sign = G.crash_seen(self.pack) or G.crash_reporter_up(self.pack)
        if sign:
            T.crashed(self.game)
            what = f"noted: the game crashed ({sign})"
        else:   # F-037: a start quit by hand (no headset pictures) was booked as a crash and the spot was dropped
            T.stopped(self.game)
            what = ("noted: the game stopped, but there is no crash sign (no crash line in its log, no crash "
                    "reporter): booked as a stop, not a crash; the spot is tried again")
        back = self._after_quit() if not self._running() else None
        return {"say": what + (f"; {back}" if back else "")}

    def report_death(self):
        T.died(self.game)
        return {"say": "noted: the player died"}

    def connector_cost(self, with_ms=None, without_ms=None):
        if with_ms is None or without_ms is None:
            T.cost(self.game, 0.0, 0.0)
            tour = T.load(self.game)
            tour["connector_say"] = ("the connector's own cost was not measured in this version (a run without it "
                                     "has no connector to drive the menus): nothing subtracted")
            T.save(self.game, tour)
            return {"say": tour["connector_say"]}
        T.cost(self.game, float(with_ms), float(without_ms))
        return {"say": T.load(self.game)["connector_say"]}

    def apply_all(self):
        if self._running() and F.needs_write(self.game):
            raise Refused("the settings are written only with the game closed: quit_game first")
        lines = F.apply(self.game)
        return {"lines": lines, "say": "; ".join(lines)}

    def result(self):
        SE.remove(self.pack, self.exe)
        lines = F.result(self.game)
        return {"lines": lines, "file": os.path.join(C.game_dir(self.game), "result.txt"),
                "say": "the result is written"}

    def stop(self, why="stopped"):
        said = []
        if self._running():
            ok, s = G.quit_game(self.pack)
            said.append(s)
        back = self._after_quit()
        if back:
            said.append(back)
        if not self._running():
            G.vrbench_off(self.pack)          # a start that never ran the game left VR Bench on (2026-12-12)
        SE.remove(self.pack, self.exe)
        if self._tour():
            T.stop(self.game, why)
            F.result(self.game)
        return {"say": "stopped (" + why + ")" + ("; " + "; ".join(said) if said else "")}

    def progress(self, doing=""):
        write_progress(self, doing)
        return {"say": "noted"}

    def vr_press(self, button, seconds=0.2, hand="right"):
        """One press of a pretend controller's button, or one push of its stick, through VR Bench: for packs whose way
        into play is a VR menu (to_play steps "do": "vr_press")."""
        if not (self.pack.get("launch") or {}).get("vrbench"):
            raise Refused("this game's pack does not use VR Bench's buttons")
        if not self._running():
            raise Refused("the game is not running")
        if button not in G.VR_BUTTONS and button not in G.VR_STICK:
            raise Refused(f"'{button}' is not a button: one of {', '.join(G.VR_BUTTONS + tuple(G.VR_STICK))}")
        if hand not in ("right", "left"):
            raise Refused("hand is right or left")
        try:
            s = max(0.05, min(float(seconds), 3.0))
        except (TypeError, ValueError):
            raise Refused("seconds must be a number (0.05 to 3)")
        ok, said = G.vr_press(self.game, button, s, hand)
        if not ok:
            raise Refused("the press did not go through VR Bench: " + said)
        return {"say": f"pressed {button} ({hand} hand, {s:g} s)"}

    def wait_log(self, text, seconds=5):
        """Wait (at most 30 s) until the game's own log says `text` since this launch: a to_play step's check."""
        if not text or len(text) < 4:
            raise Refused("say the log words to wait for (4 characters or more)")
        try:
            s = max(0.5, min(float(seconds), WAIT_MAX_S))
        except (TypeError, ValueError):
            raise Refused("seconds must be a number")
        t0 = time.time()
        while True:
            if G.log_has(self.pack, text):
                return {"found": True, "say": f"the log says '{text}' (after {time.time() - t0:.0f} s)"}
            if time.time() - t0 >= s:
                return {"found": False, "say": f"not in the log yet after {s:g} s: '{text}'",
                        "running": self._running()}
            time.sleep(0.5)

    def wait(self, seconds=5):
        """A plain pause while the game loads: the AI has no clock of its own (added 2026-11-21, the first SH2 run:
        the pack's to_play waits up to two minutes, which without this meant calling the connector over and over)."""
        try:
            s = float(seconds)
        except (TypeError, ValueError):
            raise Refused("seconds must be a number")
        s = max(1.0, min(s, WAIT_MAX_S))
        time.sleep(s)
        return {"say": f"waited {s:g} s; the game is {'running' if self._running() else 'NOT running'}",
                "running": self._running()}


def write_progress(box, doing="", last=""):
    """What the window shows: <game>/progress.json, rewritten after every tool call."""
    tour = box._tour() or {}
    active = SP.active(box.game) if tour else []
    done = [s["id"] for s in active if tour.get("spots", {}).get(s["id"], {}).get("status", "todo") != "todo"]
    at = tour.get("at")
    d = {"game": box.game, "label": box.pack.get("label"), "phase": tour.get("phase", "starting"),
         "round": tour.get("round", 0), "at": at, "at_label": (SP.get(box.game, at) or {}).get("label") if at else None,
         "step": tour.get("step"), "target": tour.get("target") or box.target, "spots_total": len(active), "spots_done": len(done), "doing": doing,
         "last": last, "when": time.strftime("%Y-%m-%d %H:%M:%S"), "toolbox_pid": os.getpid()}
    os.makedirs(C.game_dir(box.game), exist_ok=True)
    tmp = os.path.join(C.game_dir(box.game), "progress.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)
    os.replace(tmp, os.path.join(C.game_dir(box.game), "progress.json"))


NO_ARGS = {"type": "object", "properties": {}}
WAIT_MAX_S = 30                  # one wait call; a longer load is several calls with a check between
TOOLS = {
    "preflight": ("Step 1 of every run. Checks the game pack is complete, the game and its launcher are found, the VR files sit beside the launcher, no modding session holds the game, and switches the frame meter on for this game. Returns ok, problems and notes (the target, the headset, guessed pack lines). ok false: call stop with its say, then result. launch_game is refused until a preflight passed in the last hour.",
                  {"type": "object", "properties": {"headset": {"type": "boolean"}}}),
    "launch_game": ("Start the game with its pack's own launcher (headset: true only when the job says the person wears it). Refused without a passing preflight, without the VR files, while the game already runs, or while a modding session holds it. Waits up to 3 minutes; launched false = a failed launch (call game_state, then try once more; three failed launches in a row: stop). Then walk the to_play steps it returns.",
                    {"type": "object", "properties": {"headset": {"type": "boolean"}}}),
    "quit_game": ("Close the game by its OWN quit (console, Game Bridge or its window's close: what the pack says), never a kill; then puts any swapped save back and switches VR Bench off. If it says the game is still running, do not try again: stop.", NO_ARGS),
    "game_state": ("Is the game running; if it stopped, did it crash (a crash line in its log or a crash reporter); does its connector answer. Use between to_play steps and after anything surprising.", NO_ARGS),
    "spots_find": ("Step 2: starts the tour. Finds every spot the pack can reach (named saves, levels, saves loaded by a connector call) and reads each setting's value now. No spot found: stop.", NO_ARGS),
    "next_step": ("The loop's one question: what to do now. Returns do (reach, settle_wait, godmode, look_and_measure, set, connector_cost, apply_all, finish, stop) with plain words and the values to use. Do exactly that, then ask again.", NO_ARGS),
    "spot_reach": ("Get the current spot ready. A save (save slot or named save) is swapped in with the game closed; a level given at the start is set for the next launch (game closed); a connector call is RETURNED for you to make word for word (game running); a console jump is sent. If it refuses saying quit first: quit_game, then spot_reach again. Then launch_game if the game is closed, walk to_play, and spot_arrived.", NO_ARGS),
    "spot_arrived": ("Say the game is in play at the spot (label: a short place name, optional). Live-only settings are sent to the game again (a start forgets them).",
                     {"type": "object", "properties": {"label": {"type": "string"}}}),
    "settle_wait": ("Wait (up to a minute) until the frame rate stops moving at the spot, before measuring.", NO_ARGS),
    "look_and_measure": ("Turn the pretend head a full circle in 12 steps (30 s) while the frame meter records every frame; returns the verdict (holds / fails / too short, card- or processor-limited) and the numbers. Do nothing in the game meanwhile. Refused when the game is not running (report_crash if it crashed). still: true = no look-around, the person stands still (guided mode only).",
                         {"type": "object", "properties": {"still": {"type": "boolean"}}}),
    "setting_set": ("Change ONE setting (knob) to one of its steps (to), exactly as next_step said; nothing else ever changes a setting. A live-safe setting changes in the running game; any other is written to its file with the game closed (refused while it runs: quit_game, then set it again).",
                    {"type": "object", "properties": {"knob": {"type": "string"}, "to": {"type": "string"}},
                     "required": ["knob", "to"]}),
    "godmode": ("Switch the game's god mode on at this spot, when the pack has one (once per spot).", NO_ARGS),
    "report_crash": ("The game stopped on the way to or at the spot. It tells a crash (crash line or reporter) from a stop with no sign; the spot is retried, then left as unreachable. Then next_step.", NO_ARGS),
    "report_death": ("The player died at the spot (twice = unsafe, the spot is skipped). Then next_step.", NO_ARGS),
    "connector_cost": ("Record the connector's own cost per frame (with_ms, without_ms). Called with no numbers it records 'not measured' (this version does not measure it).",
                       {"type": "object", "properties": {"with_ms": {"type": "number"},
                                                         "without_ms": {"type": "number"}}}),
    "apply_all": ("Write every final setting to where the game keeps it (only with the game closed: quit_game first). Report-only settings are never written.", NO_ARGS),
    "result": ("Write the result for the person (result.txt, and the tour card for Gold Digger) and return its lines. The last call of every run.", NO_ARGS),
    "stop": ("Stop the run (why: a short plain reason): quits the game by its own quit, puts every save back, switches VR Bench off, then call result and end.",
             {"type": "object", "properties": {"why": {"type": "string"}}}),
    "wait": ("Pause 1 to 30 seconds while the game loads (you have no clock of your own); says whether the game still runs. A longer wait is several calls with the step's check between.",
             {"type": "object", "properties": {"seconds": {"type": "number"}}, "required": ["seconds"]}),
    "vr_press": ("One press of a pretend controller's button (a, b, x, y, menu, trigger, squeeze, stick_click) or one "
                 "push of its stick (up, down, left, right), for a pack whose to_play steps say vr_press. Only while "
                 "the game runs, only for packs that use VR Bench.",
                 {"type": "object", "properties": {"button": {"type": "string"}, "seconds": {"type": "number"},
                                                   "hand": {"type": "string", "enum": ["right", "left"]}},
                  "required": ["button"]}),
    "snapshot": ("Keep a picture of the pretend headset now with the tour (a to_play step that says snapshot); the "
                 "toolbox also takes one by itself in play at each spot and before each measure.",
                 {"type": "object", "properties": {"label": {"type": "string"}}}),
    "wait_log": ("Wait (at most 30 s) until the game's own log has said these words since this launch; found true or "
                 "false. For to_play steps that say wait_log (a log too busy to read through the connector).",
                 {"type": "object", "properties": {"text": {"type": "string"}, "seconds": {"type": "number"}},
                  "required": ["text"]}),
    "progress": ("Tell the window what you are doing, in a few plain words.",
                 {"type": "object", "properties": {"doing": {"type": "string"}}}),
}


def call(box, name, args):
    """(result dict, is_error)."""
    if name not in TOOLS:
        return {"say": f"there is no tool '{name}'"}, True
    G.log(box.game, f"tool: {name} {json.dumps(args)}")
    try:
        res, err = getattr(box, name)(**(args or {})), False
    except Refused as e:
        res, err = {"say": str(e), "refused": True}, True
    except SystemExit as e:
        res, err = {"say": str(e)}, True
    except TypeError as e:
        res, err = {"say": f"wrong arguments for {name}: {e}"}, True
    G.log(box.game, f"  -> {'REFUSED ' if err else ''}{res.get('say', '')[:300]}")
    try:
        write_progress(box, last=res.get("say", ""))
    except (OSError, SystemExit):
        pass
    return res, err
