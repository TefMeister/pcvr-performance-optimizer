"""find_game_test.py - finding a game that is not where Steam keeps it (OPT-071, Tefa 2026-12-12: "PCVR Performance
Optimizer must either locate installed games automatically or optionally have a button guide the app to the install
folder"): a folder the person picks is kept and used first; a folder one level too high still finds the program; a
wrong folder is refused in plain words and nothing is kept; a kept folder whose game has gone falls back to the search;
Epic and GOG installs are found by themselves. No real registry, Steam or Epic folder is read. Exit 0 = pass."""
import json
import os
import shutil
import subprocess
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


def touch(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").close()
    return path


def main():
    t = tempfile.mkdtemp(prefix="optimizer-findgame-")
    try:
        env = {"OPTIMIZER_DIR": os.path.join(t, "optimizer"), "OPTIMIZER_STEAM_LIBS": "",
               "OPTIMIZER_OTHER_ROOTS": "", "OPTIMIZER_EPIC_MANIFESTS": os.path.join(t, "no-epic")}
        os.environ.update(env)
        from engine import pack as P
        name = "resident-evil-village"
        village = P.load(name)
        check(P.exe_path(village) is None, "with no Steam library and no other store, Village is not found")

        # a folder the person picks: the game installed somewhere of its own
        own = os.path.join(t, "Games", "My Village copy")
        exe = touch(os.path.join(own, "re8.exe"))
        ok, said, got = P.set_folder(name, own)
        check(ok and os.path.normcase(got) == os.path.normcase(exe), f"the picked folder is taken ({said})")
        check(os.path.normcase(P.exe_path(P.load(name)) or "") == os.path.normcase(exe), "and used to find the game")
        check(any(r["name"] == name and r["installed"] for r in P.rows()), "the window's list now has Village")
        kept = json.load(open(os.path.join(env["OPTIMIZER_DIR"], "game-folders.json"), encoding="utf-8"))
        check(os.path.normcase(kept.get(name, "")) == os.path.normcase(own), "the folder is kept for the next start")

        # one level too high: the program is in a folder inside the one picked
        ok, said, got = P.set_folder(name, os.path.join(t, "Games"))
        check(ok and os.path.normcase(got) == os.path.normcase(exe), f"a folder one level too high still finds it ({said})")

        # a wrong folder: refused, the kept one stays
        empty = os.path.join(t, "Empty")
        os.makedirs(empty)
        ok, said, got = P.set_folder(name, empty)
        check(not ok and got is None and "re8.exe" in said, f"a folder without the game is refused, naming the program ({said})")
        kept = json.load(open(os.path.join(env["OPTIMIZER_DIR"], "game-folders.json"), encoding="utf-8"))
        check(os.path.normcase(kept.get(name, "")) == os.path.normcase(os.path.join(t, "Games")),
              "a refused folder replaces nothing")
        ok, said, _ = P.set_folder(name, os.path.join(t, "not-there"))
        check(not ok and "no such folder" in said, f"a folder that does not exist is refused ({said})")

        # the kept folder's game gone (uninstalled or moved): not found, no error
        shutil.rmtree(os.path.join(t, "Games"))
        check(P.exe_path(P.load(name)) is None, "the game gone from the kept folder: not found, nothing breaks")

        # Epic: its install manifests say where each game is
        epic_game = os.path.join(t, "Epic Games", "VillageEpic")
        exe2 = touch(os.path.join(epic_game, "re8.exe"))
        mdir = os.path.join(t, "Manifests")
        os.makedirs(mdir)
        with open(os.path.join(mdir, "ABC.item"), "w", encoding="utf-8") as f:
            json.dump({"DisplayName": "Resident Evil Village", "InstallLocation": epic_game}, f)
        os.environ["OPTIMIZER_EPIC_MANIFESTS"] = mdir
        os.environ.pop("OPTIMIZER_OTHER_ROOTS")
        roots = P._store_roots()
        check(any(os.path.normcase(r) == os.path.normcase(epic_game) for r in roots), "an Epic install is listed")
        check(os.path.normcase(P.exe_path(P.load(name)) or "") == os.path.normcase(exe2), "and the game is found in it")
        os.environ["OPTIMIZER_OTHER_ROOTS"] = ""

        # GOG-style: a store folder given to the search (the registry is read the same way in real use)
        gog = os.path.join(t, "GOG Games", "Village")
        exe3 = touch(os.path.join(gog, "bin", "re8.exe"))
        os.environ["OPTIMIZER_OTHER_ROOTS"] = gog
        os.environ["OPTIMIZER_EPIC_MANIFESTS"] = os.path.join(t, "no-epic")
        check(os.path.normcase(P.exe_path(P.load(name)) or "") == os.path.normcase(exe3),
              "a store install with the program one folder down is found")

        # the window's command
        own2 = os.path.join(t, "Games2", "RE8")
        exe4 = touch(os.path.join(own2, "re8.exe"))
        r = subprocess.run([sys.executable, "-m", "engine.cli", "gamefolder", name, own2, "--json"], cwd=ROOT,
                           env=dict(os.environ), capture_output=True, text=True, timeout=60)
        out = json.loads(r.stdout.strip() or "{}")
        check(r.returncode == 0 and out.get("ok") and os.path.normcase(out.get("exe", "")) == os.path.normcase(exe4),
              f"the window's 'gamefolder' command keeps the folder and says what it found ({r.stdout.strip()[:160]})")
        r = subprocess.run([sys.executable, "-m", "engine.cli", "gamefolder", name, empty, "--json"], cwd=ROOT,
                           env=dict(os.environ), capture_output=True, text=True, timeout=60)
        out = json.loads(r.stdout.strip() or "{}")
        check(r.returncode == 1 and out.get("ok") is False and "re8.exe" in out.get("said", ""),
              "a wrong folder through the command: refused, in plain words")
        rows = {x["name"]: x for x in P.rows()}
        check(rows[name].get("exe_name") == "re8.exe", "the window's list says each game's program (for the folder picker)")
    finally:
        shutil.rmtree(t, ignore_errors=True)
    print("find_game_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
