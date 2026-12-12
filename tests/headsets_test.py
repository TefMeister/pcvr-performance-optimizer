"""headsets_test.py - headset profiles (OPT-037): Quest 3 and Quest 2 from Meta's own pages; the headset found with no
game running (Virtual Desktop's settings name it); a target the headset cannot show is refused; the pretend headset is
set to the picked headset for a run and put back exactly after (also when it had no settings file); the runner hands
the profile to the toolbox; the result names the headset, what the run really saw, and warns when they differ.
Nothing real is touched. Exit 0 = pass."""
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


def main():
    t = tempfile.mkdtemp(prefix="optimizer-headsets-")
    os.environ.update({"OPTIMIZER_DIR": os.path.join(t, "optimizer"), "OPTIMIZER_SIM_DATA": os.path.join(t, "sim"),
                       "OPTIMIZER_PACKS_DIR": os.path.join(HERE, "packs"), "OPTIMIZER_RUNTIME": "C:\\x\\virtualdesktop-openxr.json",
                       "OPTIMIZER_PRETEND_HOME": os.path.join(t, "home"), "OPTIMIZER_FAKE_RUNNING": "0",
                       "OPTIMIZER_NO_BEGONE": "1", "OPTIMIZER_GD": ""})
    from engine import headsets as H
    p = H.profiles()
    check({"quest3", "quest2"} <= set(p), "the first profiles: Quest 3 and Quest 2 (Tefa's two headsets)")
    dr = p.get("pimax-dream-air") or {}
    check(dr.get("per_eye") == [3840, 3552] and dr.get("rates") == [72, 90] and dr.get("public_specs_only")
          and "pimax.com" in dr.get("source", ""), "the Pimax Dream Air from Pimax's public specs, marked as not measured")
    check(p["quest3"]["per_eye"] == [2064, 2208] and p["quest2"]["per_eye"] == [1832, 1920]
          and p["quest3"]["rates"] == p["quest2"]["rates"] == [72, 90, 120]
          and all("meta.com" in p[k]["source"] for k in ("quest3", "quest2")), "their numbers, each from Meta's own page")
    check(H.match("Meta Quest 3") == "quest3" and H.match("Oculus Quest2") == "quest2" and H.match("Valve Index") is None,
          "a device or system name is matched to its profile")

    vd = os.path.join(t, "vd.json")
    open(vd, "w", encoding="utf-8").write(json.dumps({"DeviceName": "Meta Quest 2", "LastConnectDate": "2026-12-12T00:00:00Z"}))
    os.environ["OPTIMIZER_VD_SETTINGS"] = vd
    d = H.detect()
    check(d["id"] == "quest2" and "Virtual Desktop" in d["how"] and "2026-12-12" in d["how"],
          "detect: the headset Virtual Desktop last streamed to, and the runtime now")
    os.environ["OPTIMIZER_VD_SETTINGS"] = os.path.join(t, "none.json")
    check(H.detect()["id"] is None, "detect: nothing named = no guess")
    for ok_rate, bad_rate in ((90, 80), (120, 144)):
        H.check_target("quest2", ok_rate)
        try:
            H.check_target("quest2", bad_rate)
            check(False, f"a Quest 2 target of {bad_rate} is refused")
        except SystemExit as e:
            check("72, 90, 120" in str(e), f"a Quest 2 target of {bad_rate} is refused, its rates said")

    # the pretend headset set to the picked headset, then put back exactly
    sim = os.path.join(t, "sim", "settings.json")
    os.makedirs(os.path.dirname(sim))
    mine = '{\n  "headset_profile": "quest3",\n  "render_width": 1280,\n  "render_height": 1400,\n  "preview_fps": 90,\n  "zoom_mode": "fill"\n}\n'
    open(sim, "w", encoding="utf-8").write(mine)
    H.sim_apply("pretend", "quest2", 72)
    s = json.load(open(sim))
    check(s["headset_profile"] == "quest2" and (s["render_width"], s["render_height"]) == (1832, 1920)
          and s["preview_fps"] == 72 and s["zoom_mode"] == "fill",
          "the pretend headset becomes a Quest 2: its full picture per eye, the target rate; its other settings kept")
    H.sim_apply("pretend", "quest3", 90)                  # a second start in the same run: the backup is not replaced
    check("back as they were" in H.sim_restore("pretend") and open(sim, encoding="utf-8").read() == mine,
          "put back exactly as it was before the run (once, whatever happened between)")
    check(H.sim_restore("pretend") == "", "nothing to put back twice")
    os.remove(sim)
    H.sim_apply("pretend", "quest3", 72)
    H.sim_restore("pretend")
    check(not os.path.exists(sim), "a pretend headset that had no settings file has none again")
    open(sim, "w", encoding="utf-8").write(mine)
    said = H.sim_apply("pretend", "pimax-dream-air", 90)
    s = json.load(open(sim))
    check(s["headset_profile"] == "quest3" and (s["render_width"], s["render_height"]) == (3840, 3552)
          and s["fov_degrees"] == 102 and s["asymmetric_fov"] is False and "public specs" in said,
          "a headset the simulator does not know: its full picture and a plain 102 degree view, said as public specs")
    H.sim_restore("pretend")
    check(open(sim, encoding="utf-8").read() == mine, "and put back after")

    # the runner hands the profile to the toolbox and the AI
    from runner import run
    cmd, prompt = run.build("pretend", "claude-code", target="90", profile="quest3")
    cfg = json.load(open(cmd[cmd.index("--mcp-config") + 1], encoding="utf-8"))
    check(cfg["mcpServers"]["optimizer"]["args"][-2:] == ["--headset-profile", "quest3"] and "Meta Quest 3" in prompt,
          "the runner: the profile to the toolbox, its name in the prompt")
    try:
        run.build("pretend", "claude-code", target="100", profile="quest3")
        check(False, "the runner refuses a target the headset cannot show")
    except SystemExit:
        check(True, "the runner refuses a target the headset cannot show")

    # the result: tuned for, what the run saw, and a warning when they differ
    from engine import tour as T
    from engine import finish as F
    from toolbox import tools
    os.makedirs(os.environ["OPTIMIZER_PRETEND_HOME"], exist_ok=True)
    box = tools.Box("pretend", target=72, profile="quest3")
    check(any("Meta Quest 3" in n for n in box.preflight()["notes"]), "preflight names the headset it is tuned for")
    box.spots_find()
    T.seen("pretend", "Oculus Quest2", 1832, 1920)
    T.stop("pretend", "test")
    text = "\n".join(F.result("pretend"))
    check("Tuned for: Meta Quest 3 (2064 x 2208 per eye" in text and "the run saw: Oculus Quest2, asking for 1832 x 1920"
          in text, "the result: the headset tuned for, and what the run really saw")
    check("! the run saw a Meta Quest 2, not the Meta Quest 3 picked" in text, "the result warns when they differ")
    print("headsets_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
