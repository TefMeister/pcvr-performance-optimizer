"""overlay_test.py - the video panel (OPT-056): it names the game and the video, shows the frame rate only from a fresh
meter reading (an old one says "--"), the target and the headset, every setting the pack can change with its value now
(by its plain name), and the pack's read-only "shown" settings from the game's own file; the file is rewritten until
its stop file appears. The recorder's encoder choice prefers the graphics card. Nothing is started. Exit 0 = pass."""
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "runner"))
fails = 0


def check(ok, what):
    global fails
    print(("  ok    " if ok else "FAIL: ") + what)
    fails += not ok


def main():
    t = tempfile.mkdtemp(prefix="optimizer-overlay-")
    try:
        os.environ.update({"OPTIMIZER_DIR": os.path.join(t, "optimizer"),
                           "OPTIMIZER_PACKS_DIR": os.path.join(t, "packs")})
        game = os.path.join(t, "game")
        os.makedirs(game)
        open(os.path.join(game, "pretend_game.exe"), "wb").close()
        with open(os.path.join(game, "config.ini"), "w") as f:
            f.write("[Other]\nShadowQuality=LOW\n[RenderConfig]\nShadowQuality=HIGHEST\nSSRSetting=true\n")
        shutil.copytree(os.path.join(HERE, "packs", "pretend"), os.path.join(t, "packs", "pretend"))
        pp = os.path.join(t, "packs", "pretend", "pack.json")
        pack = json.load(open(pp, encoding="utf-8"))
        pack["find_exe"] = {"globs": [os.path.join(game, "pretend_game.exe")]}
        pack["shown"] = [
            {"label": "Shadows", "file": "{exe_dir}\\config.ini", "section": "[RenderConfig]", "key": "ShadowQuality"},
            {"label": "Reflections", "file": "{exe_dir}\\config.ini", "section": "[RenderConfig]", "key": "SSRSetting",
             "map": {"true": "on", "false": "off"}},
            {"label": "Not there", "file": "{exe_dir}\\config.ini", "section": "[RenderConfig]", "key": "Nope"}]
        json.dump(pack, open(pp, "w", encoding="utf-8"), indent=1)

        from engine import overlay as OV
        from engine import pack as P
        from engine import settings as C
        p = P.load("pretend")
        txt = OV.text(p, "BEFORE: the game as it is", "Meta Quest 3", 72)
        check(p.get("label", "pretend") in txt.splitlines()[0], "the first line names the game")
        check("BEFORE: the game as it is" in txt, "the video's own words are on it")
        check("FPS  --" in txt, "no meter reading: the frame rate says -- (never an old number)")
        check("target 72 frames a second" in txt and "headset: Meta Quest 3" in txt, "the target and the headset")
        check("Shadows: HIGHEST" in txt, "a shown setting is read from its own section, not another with the same key")
        check("Reflections: on" in txt, "a shown setting is said by its plain name")
        check("Not there" not in txt, "a shown setting the file does not hold is left out, not 'unknown'")
        knob = p["settings"]["knobs"][0]
        check(f"{knob['label']}: " in txt, "every setting the app can change is on it")

        os.makedirs(C.meter_dir(), exist_ok=True)
        live = os.path.join(C.meter_dir(), "pretend_game.live.json")
        json.dump({"fps": 71.6, "worst_ms": 19.25, "missed": 3, "view_w": 2064, "view_h": 2208}, open(live, "w"))
        txt = OV.text(p, "AFTER", None, None)
        check("FPS 72   slowest frame 19.2 ms   late frames (2 s): 3" in txt, "a fresh reading: frame rate, slowest, late")
        check("2064 x 2208 per eye" in txt, "the picture size the game asked for")
        old = time.time() - 30
        os.utime(live, (old, old))
        txt = OV.text(p, "AFTER", None, None)
        check("FPS  --" in txt and "2064" not in txt, "a reading 30 s old is not shown")

        out = os.path.join(t, "panel.txt")
        open(out + ".stop", "w").close()        # a stop left from before is cleared, then the loop runs
        OV.run("pretend", "DURING", out, seconds=1.2)
        check(os.path.isfile(out) and "DURING" in open(out, encoding="utf-8").read(), "the panel file is written")
        check(not os.path.exists(out + ".stop"), "an old stop file does not end a new panel at once")

        import showcase_obs as S
        logs = os.path.join(t, "obs", "logs")
        os.makedirs(logs)
        S.USER_INI = os.path.join(t, "obs", "user.ini")
        with open(os.path.join(logs, "a.txt"), "w") as f:
            f.write("\t- obs_qsv11_v2 (QuickSync H.264)\n\t- obs_nvenc_h264_tex (NVIDIA NVENC H.264)\n\t- obs_x264\n")
        check(S.rec_encoder() == "nvenc", "the recorder takes the graphics card's encoder first")
        with open(os.path.join(logs, "a.txt"), "w") as f:
            f.write("\t- obs_x264 (x264)\n")
        check(S.rec_encoder() == "x264", "no card encoder: x264")
        with open(S.USER_INI, "w", newline="\r\n") as f:
            f.write("[Basic]\nProfile=Mine\nProfileDir=Mine\nSceneCollection=My scenes\nSceneCollectionFile=My_scenes.json\nX=1\n")
        was = S.last_used()
        with open(S.USER_INI, "w", newline="\r\n") as f:
            f.write("[Basic]\nProfile=PCVR Optimizer showcase\nProfileDir=PCVR_Optimizer_showcase\n"
                    "SceneCollection=Untitled\nSceneCollectionFile=Untitled.json\nX=1\n")
        S.put_last_used(was)
        back = S.last_used()
        check(back == was and "X=1" in open(S.USER_INI).read(), "OBS's last-used profile and scenes are put back")
    finally:
        shutil.rmtree(t, ignore_errors=True)
    print("overlay test: " + ("PASS" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
