"""pack_test.py - game packs: the shipped Silent Hill 2 pack is complete, a pack missing its quit is told so in plain
words, a setting that lives only in the running game must be marked safe to change live, and the window's list of
packs. Exit 0 = pass."""
import contextlib
import copy
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
fails = 0


def check(ok, what):
    global fails
    print(("  ok    " if ok else "FAIL: ") + what)
    fails += not ok


def main():
    t = tempfile.mkdtemp(prefix="optimizer-pack-")
    os.environ["OPTIMIZER_DIR"] = os.path.join(t, "optimizer")
    from engine import pack as P
    from engine import cli

    # sh2_pack_complete
    check("silent-hill-2" in P.list_packs(), "sh2_pack_complete: the Silent Hill 2 pack ships")
    sh2 = P.load("silent-hill-2")
    problems = P.check(sh2)
    check(problems == [], "sh2_pack_complete: its check finds nothing missing" + (f" ({problems})" if problems else ""))
    knobs = {k["id"]: k for k in sh2["settings"]["knobs"]}
    check(set(knobs) == {"rt_reflections", "shadow_res", "ao", "local_exposure", "dlss_level", "xr_scale"},
          "sh2_pack_complete: the six agreed settings, nothing else")
    check(not any("ScreenPercentage" in k.get("key", "") or k.get("key", "").startswith("sg.") for k in knobs.values()),
          "sh2_pack_complete: no r.ScreenPercentage, no sg.* groups")
    check(all("keep" in k for k in knobs.values()) and knobs["rt_reflections"]["keep"] is None
          and knobs["dlss_level"]["keep"], "sh2_pack_complete: each setting says where it lasts (or that it does not)")
    check(os.path.isfile(os.path.join(P.pack_dir("silent-hill-2"), sh2["swap_tool"])),
          "sh2_pack_complete: the save swapper ships inside the pack")

    # pack_missing_quit_is_named
    noquit = copy.deepcopy(sh2)
    del noquit["quit"]
    check(P.check(noquit) == ["no way to quit the game by its own means"],
          "pack_missing_quit_is_named: exactly one problem, in plain words")

    # no_live_knob_without_safe
    bad = copy.deepcopy(sh2)
    for k in bad["settings"]["knobs"]:
        if k["id"] == "ao":
            k.pop("live_safe")
    probs = P.check(bad)
    check(len(probs) == 1 and "ao" in probs[0] and "safe" in probs[0],
          "no_live_knob_without_safe: a live-only setting not marked safe live is a problem")

    # the window's list (engine.cli packs --json)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(["packs", "--json"])
    rows = json.loads(out.getvalue())
    sh2_row = [r for r in rows if r["name"] == "silent-hill-2"]
    check(code == 0 and sh2_row and sh2_row[0]["label"] and "installed" in sh2_row[0] and sh2_row[0]["complete"],
          "packs --json lists each pack with its label, whether the game is on this PC, and whether it is complete")

    # launcher_newest_release: with several releases of a mod's launcher on the PC, the newest one is used
    import time
    from toolbox import game as G
    rel = os.path.join(t, "releases")
    for v, age in (("Mod 0.1.0", 3000), ("Mod 0.1.2", 1000), ("Mod 0.1.1", 2000)):
        os.makedirs(os.path.join(rel, v))
        exe = os.path.join(rel, v, "Launch.exe")
        open(exe, "w").close()
        os.utime(exe, (time.time() - age, time.time() - age))
    fake = {"name": "x", "launch": {"program": "Launch.exe", "find": [os.path.join(rel, "*", "Launch.exe")]}}
    got = G.launcher(fake)
    check(got and os.path.basename(os.path.dirname(got)) == "Mod 0.1.2",
          f"launcher_newest_release: the newest release's launcher is used ({got})")
    sh2_find = " ".join(sh2["launch"]["find"])
    check("SH2 builds" in sh2_find and "releases" in sh2_find,
          "the Silent Hill 2 pack also looks where the mod's releases are kept")

    # the feature round's three packs (OPT-004/005/006): complete, with Tefa's rules and every guess written down
    real = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "packs")
    for name in ("the-darkness", "resident-evil-village", "fallout-ttw-vr"):
        pk = json.load(open(os.path.join(real, name, "pack.json"), encoding="utf-8"))
        pk["name"] = name
        old = os.environ.get("OPTIMIZER_PACKS_DIR")
        os.environ["OPTIMIZER_PACKS_DIR"] = real
        probs = P.check(pk)
        if old is None:
            os.environ.pop("OPTIMIZER_PACKS_DIR")
        else:
            os.environ["OPTIMIZER_PACKS_DIR"] = old
        check(not probs, f"{name}: the pack is complete" + (f" ({probs})" if probs else ""))
        check(len(pk.get("rules") or []) >= 3 and pk.get("unchecked"),
              f"{name}: Tefa's rules written in it, and what is still a guess")
    dk = json.load(open(os.path.join(real, "the-darkness", "pack.json"), encoding="utf-8"))
    check(dk["connector"]["kind"] == "game_bridge" and dk["quit"]["bridge_cmd"] == "quit"
          and dk["spots_find"]["level_reach"] == "launch_env" and dk["launch"]["vrbench"],
          "the-darkness: the Game Bridge, its own quit, levels given at the start, VR Bench's buttons")
    check(not any(l["id"] in ("NY1_Orphanage", "NY2_Turkish", "NY2_Church") for l in dk["spots_find"]["levels"]),
          "the-darkness: never the three levels that sit black (a texture file the game copy lacks)")
    re8 = json.load(open(os.path.join(real, "resident-evil-village", "pack.json"), encoding="utf-8"))
    check(re8.get("named_saves", {}).get("slot_file") == "data001Slot.bin" and not re8["spots_find"],
          "resident-evil-village: spots are named saves only, never slot numbers")
    check(any("DLSS stays off" in r for r in re8["rules"]) and all("AlternateFrame" not in k["key"]
                                                                  for k in re8["settings"]["knobs"]),
          "resident-evil-village: DLSS off is a rule; Alternate Frame Rendering is never a lever")
    fo = json.load(open(os.path.join(real, "fallout-ttw-vr", "pack.json"), encoding="utf-8"))
    check(all(k.get("report_only") and k["kind"] == "mo2_mod" for k in fo["settings"]["knobs"]),
          "fallout-ttw-vr: every HD pack is report only (measured, never removed)")
    check(all("TTW VR - MCP" in k["file"] for k in fo["settings"]["knobs"]) and "TTW VR - MCP" in fo["launch"]["args"],
          "fallout-ttw-vr: only the 'TTW VR - MCP' profile, never Tefa's play profile")

    old = os.environ.get("OPTIMIZER_PACKS_DIR")
    os.environ["OPTIMIZER_PACKS_DIR"] = real
    try:
        rows = {r["name"]: r for r in P.rows()}
    finally:
        if old is None:
            os.environ.pop("OPTIMIZER_PACKS_DIR")
        else:
            os.environ["OPTIMIZER_PACKS_DIR"] = old
    check(all(rows[n]["standalone"] and not rows[n]["needs_ai"] for n in rows if rows[n]["complete"]),
          "guided mode (OPT-070): every complete pack runs with no AI, Silent Hill 2 and Fallout too")
    print("pack_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
