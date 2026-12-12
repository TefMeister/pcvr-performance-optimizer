"""reach_test.py - what the three new game packs need (OPT-004/005/006): named saves (a library, a swap proven by hash,
the files given the time of now when put back), spots reached by a level jump given at launch, by a connector call
the AI makes word for word, and by a named save; VR Bench presses (pretend); quits by the Game Bridge's own quit and by
the game's own window; a crash log that is a new file every run; a Mod Organizer mod switch; and the report-only
survey (an HD pack measured without it at the worst spots, then put back, never applied). Nothing real is touched.
Exit 0 = pass."""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
fails = 0
T = tempfile.mkdtemp(prefix="optimizer-reach-")
os.environ["OPTIMIZER_DIR"] = os.path.join(T, "optimizer")
os.environ["OPTIMIZER_NO_GPU"] = "1"
os.environ["OPTIMIZER_UEVR_BASE"] = "http://127.0.0.1:9"
os.environ["OPTIMIZER_FAKE_RUNNING"] = "0"
os.environ["OPTIMIZER_FAKE_VRBENCH"] = "1"
os.environ["OPTIMIZER_PACKS_DIR"] = os.path.join(T, "packs")


def check(ok, what):
    global fails
    print(("  ok    " if ok else "FAIL: ") + what)
    fails += not ok


def rows(fps, n=900):
    iv, t, out = 1000.0 / fps, 0.0, []
    for _ in range(n):
        t += iv
        out.append({"t_ms": t, "interval_ms": iv, "period_ms": 1000.0 / 72, "work_ms": iv * 0.7})
    return out


def write_pack(name, extra):
    d = os.path.join(os.environ["OPTIMIZER_PACKS_DIR"], name)
    os.makedirs(d, exist_ok=True)
    home = os.path.join(T, "home-" + name)
    os.makedirs(os.path.join(home, "vr"), exist_ok=True)
    open(os.path.join(home, "game.exe"), "w").close()
    open(os.path.join(home, "start.py"), "w").write("print('pretend')\n")
    open(os.path.join(home, "vr", "x.dll"), "w").close()
    p = {"name": name, "label": name, "exe": "game.exe", "find_exe": {"globs": [os.path.join(home, "game.exe")]},
         "launch": {"program": "start.py", "find": [os.path.join(home, "start.py")], "args": [], "env": {}},
         "vr_files": ["vr\\x.dll"], "to_play": [{"do": "wait", "seconds": 1}], "quit": {"window_close": ""},
         "settings": {"knobs": [{"id": "k", "label": "K", "kind": "ini", "file": os.path.join(home, "s.ini"),
                                 "key": "K", "steps": ["0", "1"], "default": 1, "shows": 1, "cost": 1,
                                 "keep": os.path.join(home, "s.ini")}]},
         "spots_find": {}, "godmode": None, "connector": {"name": "none", "kind": "none"},
         "crash_signs": {"log": "", "lines": ["CRASH"]}, "picture": {"w": 100, "h": 100}, "settle": 0}
    p.update(extra)
    json.dump(p, open(os.path.join(d, "pack.json"), "w"))
    return p, home


def named_saves():
    from engine import saves as SV
    from engine import spots as SP
    sd = os.path.join(T, "steam", "userdata", "42", "1196590", "remote", "win64_save")
    os.makedirs(sd)
    open(os.path.join(sd, "data001Slot.bin"), "w").write("church")
    open(os.path.join(sd, "data00-1.bin"), "w").write("system")
    p, _ = write_pack("village-t", {"named_saves": {"save_dir": os.path.join(T, "steam", "userdata", "*", "1196590",
                                                                              "remote", "win64_save"),
                                                    "slot_file": "data001Slot.bin"}})
    check(SV.names(p) == [], "named saves: an empty library has no names")
    SV.keep(p, "Village - Church")
    open(os.path.join(sd, "data001Slot.bin"), "w").write("castle")
    SV.keep(p, "Castle hall")
    open(os.path.join(sd, "data001Slot.bin"), "w").write("mine: the person's own")
    check(SV.names(p) == ["Castle hall", "Village - Church"], "named saves: kept under their names")
    try:
        SV.keep(p, "bad/name")
        check(False, "named saves: a name with / is refused")
    except SV.SaveError:
        check(True, "named saves: a name with / is refused")
    SP.find("village-t", p)
    sp = {s["id"]: s for s in SP.active("village-t")}
    check(sp.get("save:Village - Church", {}).get("reach") == {"kind": "named_save", "value": "Village - Church"},
          "named saves: each is a spot, reached by its name (never a slot number)")
    old = time.time() - 3600
    os.utime(os.path.join(sd, "data00-1.bin"), (old, old))
    SV.start(p, "Village - Church")
    check(open(os.path.join(sd, "data001Slot.bin")).read() == "church" and SV.in_force(p),
          "named saves: the named save is where the way into play loads it")
    open(os.path.join(sd, "data00-1.bin"), "w").write("the game wrote this")
    open(os.path.join(sd, "new.bin"), "w").write("added by the run")
    said = SV.end(p)
    check(open(os.path.join(sd, "data001Slot.bin")).read() == "mine: the person's own"
          and open(os.path.join(sd, "data00-1.bin")).read() == "system" and not os.path.exists(os.path.join(sd, "new.bin"))
          and "proven by hash" in said and not SV.in_force(p),
          "named saves: every save put back, the added file gone, proven by hash")
    check(os.path.getmtime(os.path.join(sd, "data00-1.bin")) > time.time() - 60,
          "named saves: a restored file gets the time of now (a cloud sync keeps the person's file)")
    try:
        SV.start(p, "nope")
        check(False, "named saves: an unknown name is refused")
    except SV.SaveError as e:
        check("Castle hall" in str(e), "named saves: an unknown name is refused, the names said")


def spot_kinds():
    from engine import spots as SP
    jump = ("setgamekey(\"DEFAULTSPAWNFLAGS\",\"{state}\"); cachecommand(\"cg_blackloading(); campaignmap('{name}')\")")
    p, _ = write_pack("dark-t", {"spots_find": {"level_reach": "launch_env",
                                                "env": {"DK_DEVMENU": "1", "DK_DEVMENU_MAIN_CMD": jump},
                                                "levels": [{"id": "NY1_Pier19", "label": "Pier 19",
                                                            "fill": {"state": "ny1+layer1"}}]}})
    SP.find("dark-t", p)
    s = SP.active("dark-t")[0]
    check(s["reach"]["kind"] == "launch_env" and s["reach"]["value"]["DK_DEVMENU"] == "1"
          and "campaignmap('NY1_Pier19')" in s["reach"]["value"]["DK_DEVMENU_MAIN_CMD"]
          and "\"ny1+layer1\"" in s["reach"]["value"]["DK_DEVMENU_MAIN_CMD"],
          "launch_env: the level's jump line, its map and story state filled in")
    sv = os.path.join(T, "fo-saves")
    os.makedirs(sv)
    open(os.path.join(sv, "Megaton.fos"), "w").close()
    p, _ = write_pack("fo-t", {"spots_find": {"save_glob": os.path.join(sv, "*.fos"), "reach": "agent_call",
                                              "call": {"tool": "fnv_console", "args": {"command": "load {name}"}}}})
    SP.find("fo-t", p)
    s = SP.active("fo-t")[0]
    check(s["id"] == "save:Megaton" and s["reach"] == {"kind": "agent_call", "value": {"tool": "fnv_console",
                                                                                     "args": {"command": "load Megaton"}}},
          "agent_call: a named save file is a spot, loaded by the call the pack gives, with its name")


def toolbox_reach():
    from engine import tour as TR
    from toolbox import tools, game as G
    box = tools.Box("dark-t")
    box.spots_find()
    TR.next_step("dark-t")
    os.environ["OPTIMIZER_FAKE_RUNNING"] = "1"
    try:
        box.spot_reach()
        check(False, "launch_env: refused while the game runs")
    except tools.Refused as e:
        check("quit_game first" in str(e), "launch_env: refused while the game runs (quit first)")
    tr = TR.load("dark-t")
    tr["here"] = tr["at"]
    TR.save("dark-t", tr)
    check(box.spot_reach().get("already_here"), "a spot the running game already stands at is reached with no restart")
    tr["here"] = None
    TR.save("dark-t", tr)
    os.environ["OPTIMIZER_FAKE_RUNNING"] = "0"
    res = box.spot_reach()
    check("set for the next start" in res["say"] and G.launch_env(box.pack).get("DK_DEVMENU") == "1",
          "launch_env: the level is kept for the next launch")
    box = tools.Box("fo-t")
    box.spots_find()
    TR.next_step("fo-t")
    try:
        box.spot_reach()
        check(False, "agent_call: refused with the game closed")
    except tools.Refused:
        check(True, "agent_call: refused with the game closed")
    os.environ["OPTIMIZER_FAKE_RUNNING"] = "1"
    res = box.spot_reach()
    check(res.get("call") == {"tool": "fnv_console", "args": {"command": "load Megaton"}}
          and "exactly this call" in res["say"], "agent_call: the AI is given the exact connector call")
    # vr_press
    try:
        box.vr_press("a")
        check(False, "vr_press: refused for a pack that does not use VR Bench")
    except tools.Refused:
        check(True, "vr_press: refused for a pack that does not use VR Bench")
    p, _ = write_pack("vb-t", {"launch": dict(box.pack["launch"], vrbench=True)})
    vb = tools.Box("vb-t")
    check("pressed menu" in vb.vr_press("menu", 1.2)["say"], "vr_press: a press goes through VR Bench")
    for bad in (("q",), ("a", 0.2, "middle")):
        try:
            vb.vr_press(*bad)
            check(False, f"vr_press: {bad} refused")
        except tools.Refused:
            check(True, f"vr_press: {bad} refused")
    # quit by the game's own window (pretend)
    os.environ["OPTIMIZER_FAKE_WINDOW_CLOSE"] = "1"
    os.environ["OPTIMIZER_QUIT_WAIT_S"] = "1"
    ok, said = G.quit_game(dict(vb.pack, quit={"window_close": "darknessrecomp"}))
    check(not ok and "NOT killed" in said, "window_close: asked politely; a game that stays is never killed")
    os.environ["OPTIMIZER_FAKE_RUNNING"] = "0"
    # a crash log that is a new file each run
    logs = os.path.join(T, "logs")
    os.makedirs(logs)
    open(os.path.join(logs, "old.log"), "w").write("CRASH from an earlier run\n")
    old = time.time() - 600
    os.utime(os.path.join(logs, "old.log"), (old, old))
    pk = dict(vb.pack, crash_signs={"log": os.path.join(logs, "*.log"), "lines": ["CRASH"]})
    G._mark_log_start(pk)
    check(G.crash_seen(pk) is None, "crash log pattern: an earlier run's crash line is not this run's")
    open(os.path.join(logs, "new.log"), "w").write("... CRASH ...\n")
    check(G.crash_seen(pk) == "CRASH", "crash log pattern: this run's new log file is read")
    # wait_log: the game's own (flooding) log, read from its files since the launch
    p2, _ = write_pack("log-t", {"log": os.path.join(logs, "*.log")})
    lb = tools.Box("log-t")
    G._mark_log_start(dict(lb.pack, crash_signs={"log": os.path.join(logs, "*.log")}))
    os.utime(os.path.join(logs, "new.log"), (old, old))
    check(lb.wait_log("[DEVMENU] cheat", 0.5)["found"] is False, "wait_log: words not said since the launch are not found")
    open(os.path.join(logs, "run2.log"), "w").write("... [DEVMENU] cheat: campaignmap ...\n")
    check(lb.wait_log("[DEVMENU] cheat", 2)["found"] is True, "wait_log: found in this run's log file")


def mo2():
    from engine import knobs as K
    ml = os.path.join(T, "mo2", "profiles", "TTW VR - MCP", "modlist.txt")
    os.makedirs(os.path.dirname(ml))
    text = "# This file was automatically generated by Mod Organizer.\r\n+NMC Texture Pack for TTW\r\n-Old thing\r\n+YUP TTW\r\n"
    open(ml, "w", newline="").write(text)
    k = {"id": "nmc", "label": "NMC Texture Pack", "kind": "mo2_mod", "file": ml, "key": "NMC Texture Pack for TTW",
         "steps": ["off", "on"], "shows": 3, "cost": 2, "report_only": True, "keep": ml}
    check(K.get_value(k, {}) == "on", "mo2_mod: '+Name' reads as on")
    K.set_value(k, "off", {}, "fo-t")
    check(open(ml, newline="").read() == text.replace("+NMC", "-NMC"), "mo2_mod: switched off, nothing else touched")
    try:
        K.set_value(dict(k, key="Not there"), "on", {}, "fo-t")
        check(False, "mo2_mod: an unknown mod is refused")
    except SystemExit:
        check(True, "mo2_mod: an unknown mod is refused")
    K.restore_all("fo-t")
    check(open(ml, newline="").read() == text, "mo2_mod: undo puts the list back exactly")
    from engine import settings as C
    check(any("off" in p for p in C.check_profile({"knobs": [dict(k, steps=["0", "1"])]})),
          "mo2_mod: steps must be off / on")
    return k


def survey(nmc):
    from engine import tour as TR
    from engine import finish as F
    ml = nmc["file"]
    sv = os.path.join(T, "fo-saves2")
    os.makedirs(sv)
    for n in ("Megaton", "Novac", "Calm"):
        open(os.path.join(sv, n + ".fos"), "w").close()
    p, home = write_pack("fo-s", {"spots_find": {"save_glob": os.path.join(sv, "*.fos"), "reach": "agent_call",
                                                 "call": {"tool": "fnv_console", "args": {"command": "load {name}"}}}})
    p["settings"]["knobs"].append(nmc)
    TR.begin("fo-s", p, build="b1")
    # measures: Megaton 60 (worst), Novac 66, Calm 90; without the pack: +12 at Megaton, +1 at Novac
    fps = {"save:Megaton": 60, "save:Novac": 66, "save:Calm": 90}
    seen, sets = [], []
    for _ in range(300):
        st = TR.next_step("fo-s")
        seen.append(st["do"])
        if st["do"] == "reach":
            TR.arrived("fo-s")
        elif st["do"] == "settle_wait":
            TR.settled("fo-s")
        elif st["do"] == "look_and_measure":
            tour = TR.load("fo-s")
            nmc_on = tour["levels"]["nmc"] == 1
            base = fps[tour["at"]] + (0 if nmc_on else {"save:Megaton": 12, "save:Novac": 1}.get(tour["at"], 0))
            TR.measured("fo-s", rows(base), {"load_avg": 98})
        elif st["do"] == "set":
            sets.append((st["knob"], st["to"], st.get("dir")))
            TR.changed("fo-s", st["knob"], st["to"])
        elif st["do"] in ("apply_all", "connector_cost"):
            if st["do"] == "connector_cost":
                TR.cost("fo-s", 10.0, 10.0)
                continue
            break
    tour = TR.load("fo-s")
    nmc_sets = [s for s in sets if s[0] == "nmc"]
    check(nmc_sets == [("nmc", "off", "survey"), ("nmc", "on", "back"), ("nmc", "off", "survey"), ("nmc", "on", "back")],
          "survey: the pack turned off for one test at each of the 2 worst spots, put back after each")
    res = tour["survey"]["results"]["nmc"]
    check(set(res) == {"save:Megaton", "save:Novac"}, "survey: measured at the two worst spots only")
    check(tour["levels"]["nmc"] == 1 and all(c.get("knob") != "nmc" or c["dir"] in ("survey", "back", "measured without")
                                             for c in tour["changes"]),
          "survey: never tuned: the pack is on as it was")
    F.apply("fo-s")
    check(open(ml, newline="").read().count("+NMC Texture Pack for TTW") == 1,
          "survey: apply never writes it (the mod list as it was)")
    lines = F.result("fo-s")
    text = "\n".join(lines)
    check("nothing was removed: you decide" in text, "survey: the result says nothing was removed, the person decides")
    meg = next(l for l in lines if l.strip().startswith("Megaton:") and "without" in l)
    nov = next(l for l in lines if l.strip().startswith("Novac:") and "without" in l)
    check("costs a lot here" in meg and "60 a second with it, 72 without" in meg,
          "survey: Megaton: 60 with, 72 without (2.8 ms), costs a lot")
    check("costs some here" in nov or "costs almost nothing" in nov, "survey: Novac: a small cost, said so")


def main():
    named_saves()
    spot_kinds()
    toolbox_reach()
    k = mo2()
    survey(k)
    print("reach_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
