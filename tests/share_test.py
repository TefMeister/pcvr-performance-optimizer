"""share_test.py - the Share button's report (OPT-031): it holds the result, the costs table, the headset and the PC's
parts; the login, the home folder, the PC's name, e-mail addresses and user-folder paths are taken out, but the PC's part
names are not blanked even when the PC is named like a part; it stays under the size a GitHub address carries; the
address opens a ready-filled issue on the app's repo with the tour-report label; the collector finds the reports among
the issues. Nothing is sent. Exit 0 = pass."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
fails = 0


def check(ok, what):
    global fails
    print(("  ok    " if ok else "FAIL: ") + what)
    fails += not ok


def main():
    t = tempfile.mkdtemp(prefix="optimizer-share-")
    home = os.path.expanduser("~")
    os.environ.update({"OPTIMIZER_DIR": os.path.join(t, "optimizer"), "OPTIMIZER_NO_GPU": "1", "OPTIMIZER_GD": "",
                       "OPTIMIZER_NO_BEGONE": "1", "OPTIMIZER_FAKE_RUNNING": "0", "COMPUTERNAME": "GeForce",
                       "OPTIMIZER_PCINFO": json.dumps({"processor": "Pretend CPU 9000", "graphics": "NVIDIA GeForce RTX 5080",
                                                       "memory_gb": 32, "windows": "Windows 11"})})
    from engine import share as SH
    from engine import tour as T
    from engine import finish as F
    from guard_test import rows
    login = os.path.basename(home)
    dirty = f"log at {home}\\x.txt and C:\\Users\\someone\\y, mail me at a.b@example.com, {login} ran it"
    clean = SH.scrub(dirty)
    check(home not in clean and "someone" not in clean and "a.b@example.com" not in clean and login not in clean,
          "scrub: the home folder, any user folder, e-mail addresses and the login are taken out")
    ini = os.path.join(t, "g.ini")
    open(ini, "w").write("Shadows=1\n")
    pack = {"name": "sh", "pack": "sh", "exe": "sh.exe", "lanes_prefix": "sh-vr", "godmode": None, "settle": 0,
            "settings": {"knobs": [{"id": "shadows", "label": "Shadows", "kind": "ini", "file": ini, "key": "Shadows",
                                    "steps": ["0", "1", "2"], "floor": 0, "shows": 2, "cost": 2, "restart": True,
                                    "keep": ini}]},
            "spots_find": {"levels": [{"id": "busy"}], "level_reach": "console"}}
    T.begin("sh", pack, build="b1", target=90)
    for _ in range(100):
        st = T.next_step("sh")
        if st["do"] == "reach":
            T.arrived("sh")
        elif st["do"] == "settle_wait":
            T.settled("sh")
        elif st["do"] == "look_and_measure":
            T.measured("sh", rows({0: 95, 1: 80, 2: 70}[T.load("sh")["levels"]["shadows"]]), {"load_avg": 98})
        elif st["do"] == "set":
            T.changed("sh", st["knob"], st["to"])
        elif st["do"] == "connector_cost":
            T.cost("sh", 1.0, 1.0)
        else:
            break
    F.apply("sh")
    F.result("sh")
    title, body = SH.report("sh")
    check(title == "[tour report] sh, 90 frames a second", "the title: a tour report, the game and its target")
    check("WHERE IT STARTED" in body and "costs.tsv" in body and "Lanes project: sh-vr" in body,
          "the body: the result, the costs table, the game's project")
    check("NVIDIA GeForce RTX 5080" in body and "Pretend CPU 9000" in body,
          "the PC's parts are there whole, even with the PC named like a part ('GeForce')")
    check(home not in body and "@" not in body.replace("<e-mail taken out>", ""), "nothing of the PC's owner in it")
    check(len(body) <= SH.MAX_CHARS, "short enough for a GitHub address")
    u = SH.url(title, body)
    check(u.startswith("https://github.com/TefMeister/pcvr-performance-optimizer/issues/new?") and "labels=tour-report"
          in u, "the address opens a ready-filled issue on the app's repo, labelled tour-report")
    issues = os.path.join(t, "issues.json")
    json.dump([{"number": 7, "title": title, "body": body, "createdAt": "2026-12-12"},
               {"number": 8, "title": "a question", "body": "hi", "createdAt": "2026-12-12"}], open(issues, "w"))
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "collect_reports.py"), "--dry"], capture_output=True,
                       text=True, env=dict(os.environ, OPTIMIZER_FAKE_ISSUES=issues))
    check("would shelve #7" in r.stdout and "for sh-vr" in r.stdout and "#8" not in r.stdout,
          "the collector: only tour reports, shelved for the project the report names")
    print("share_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
