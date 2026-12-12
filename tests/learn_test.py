"""learn_test.py - "learn this game" (OPT-007): the read-only toolbox an AI drafts a new game's pack with. It reads only
the game's notes and folders (never anything else, never a binary file), writes only the draft, and marks every
field it was not given a source for as a guess for a person to check; the draft shows in the game list as a draft;
the runner gives the AI only that toolbox (and a connector's look-only tools when named). Driven over the server's
pipe as an AI drives it. Nothing is launched. Exit 0 = pass."""
import json
import os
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


def main():
    t = tempfile.mkdtemp(prefix="optimizer-learn-")
    os.environ["OPTIMIZER_DIR"] = os.path.join(t, "optimizer")
    os.environ["OPTIMIZER_LANES_CONF"] = os.path.join(t, "no-lanes.conf")
    lib = os.path.join(t, "steam")
    game = os.path.join(lib, "steamapps", "common", "Pretend Quest Remastered")
    os.makedirs(os.path.join(game, "Binaries"))
    open(os.path.join(game, "Binaries", "PQR.exe"), "wb").write(b"MZ\x00\x00binary")
    open(os.path.join(game, "settings.ini"), "w").write("[Video]\nShadows=2\nViewDistance=3\n")
    os.environ["OPTIMIZER_STEAM_LIBS"] = lib
    other = os.path.join(lib, "steamapps", "common", "Some Other Game")
    os.makedirs(other)
    open(os.path.join(other, "secret.txt"), "w").write("not this game's")
    notes = os.path.join(t, "notes")
    os.makedirs(notes)
    open(os.path.join(notes, "board.md"), "w").write("# Pretend Quest\nRule: shadows never below 1.\nQuit: Alt+F4 closes it.\n")
    os.environ["LOCALAPPDATA"] = os.path.join(t, "local")
    os.makedirs(os.path.join(t, "local", "PretendQuest"))
    from toolbox import learn as LN
    from engine import pack as P

    L = LN.Learner("Pretend Quest", notes=notes)
    s = L.learn_sources()
    check(len(s["sources"]) == 1 and s["sources"][0]["id"] == "n1", "learn_sources: the notes folder's note, with an id")
    r = L.learn_read("n1", 2, 1)
    check(r["text"] == "Rule: shadows never below 1." and r["next"] == 3, "learn_read: a part of a note, and where next")
    g = L.learn_games()
    check(game in g["folders"] and other not in g["folders"] and os.path.join(t, "local", "PretendQuest") in g["folders"],
          "learn_games: the game's own folders (Steam, AppData), not other games'")
    check(any(e.startswith("settings.ini") for e in L.learn_list(game)["entries"]), "learn_list: the game's folder")
    check("Shadows=2" in L.learn_peek(os.path.join(game, "settings.ini"))["text"], "learn_peek: a settings file read")
    for bad, why in ((os.path.join(other, "secret.txt"), "another game's folder"),
                     (os.path.join(t, "notes", "..", "steam", "steamapps", "common", "Some Other Game", "secret.txt"),
                      "a way round through .."),
                     (os.path.join(game, "Binaries", "PQR.exe"), "a program (binary)")):
        res, err = LN.call(L, "learn_peek", {"path": bad})
        check(err and res.get("refused"), f"learn_peek refuses {why}")
    res, err = LN.call(L, "learn_read", {"id": "n9"})
    check(err, "learn_read refuses a note that is not listed")
    tpl = L.learn_template()
    check("pack.json fields" in tpl["format"] and "toml" in tpl["kinds"] and '"silent-hill-2"' in tpl["example_pack"],
          "learn_template: the format, the kinds, and a finished pack")

    # the draft: every field without a source is a guess, listed for a person
    pack = {"label": "Pretend Quest Remastered", "exe": "PQR.exe",
            "find_exe": {"globs": [os.path.join(game, "Binaries", "PQR.exe")]},
            "launch": {"program": "PQR.exe", "args": []}, "vr_files": ["Binaries\\PQR.exe"],
            "to_play": [{"do": "wait", "seconds": 30}], "quit": {"window_close": ""},
            "settings": {"knobs": [{"id": "shadows", "label": "Shadows", "kind": "ini",
                                    "file": os.path.join(game, "settings.ini"), "section": "[Video]", "key": "Shadows",
                                    "steps": ["1", "2", "3"], "floor": 0, "shows": 2, "cost": 2, "restart": True,
                                    "keep": os.path.join(game, "settings.ini")}]},
            "rules": ["shadows never below 1"]}
    res = L.learn_draft(pack, {"exe": "folder: " + game, "settings": "folder: settings.ini", "rules": "note: n1",
                               "quit": "note: n1", "launch": "guess"})
    d = json.load(open(res["file"], encoding="utf-8"))
    check(d["draft"] is True and d["name"] == "pretend-quest", "learn_draft: written as a draft under the game's name")
    for f in ("launch", "to_play", "vr_files", "find_exe"):
        check(any(u.startswith(f + ":") for u in d["unchecked"]), f"learn_draft: '{f}' (no source, or a guess) is marked to check")
    check(not any(u.startswith(f + ":") for u in d["unchecked"] for f in ("rules", "quit", "settings")),
          "learn_draft: fields read in a note or a folder are not marked")
    check(res["problems"] and any("spots" in p for p in res["problems"]),
          "learn_draft: what the pack still lacks is said (no spots)")
    check(res["file"].startswith(os.path.join(os.environ["OPTIMIZER_DIR"], "drafts")),
          "learn_draft: only into PCVR Performance Optimizer's drafts folder, never the app's packs")
    os.environ["OPTIMIZER_PACKS_DIR"] = os.path.join(t, "no-packs")
    row = next((r for r in P.rows() if r["name"] == "pretend-quest"), None)
    check(row and row["draft"] and row["unchecked"] >= 4, "the draft shows in the game list as a draft, with its count")

    # the server's learn mode over its pipe: only the learn tools
    env = dict(os.environ)
    p = subprocess.Popen([sys.executable, os.path.join(ROOT, "toolbox", "server.py"), "--learn", "Pretend Quest",
                          "--notes", notes], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         env=env, text=True, encoding="utf-8")
    p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}) + "\n")
    p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}) + "\n")
    p.stdin.flush()
    p.stdout.readline()
    names = {x["name"] for x in json.loads(p.stdout.readline())["result"]["tools"]}
    p.stdin.close()
    p.wait(10)
    check(names == set(LN.TOOLS) and "launch_game" not in names and "setting_set" not in names,
          "server --learn: only the read-only learn tools, nothing that launches or changes")

    # the runner: the learn toolbox only (and a connector's look-only tools when named)
    from runner import run
    cmd, prompt, d = run.build_learn("Pretend Quest", notes=notes)
    allow = cmd[cmd.index("--allowedTools") + 1].split(",")
    check(allow == ["mcp__optimizer__*"] and cmd[cmd.index("--tools") + 1] == "",
          "runner --learn: only the learn toolbox, no built-in tool")
    check("learn a new game" in prompt and "Pretend Quest" in prompt, "runner --learn: the learn job is the prompt")
    known = run.connectors()
    check(set(known) >= {"uevr", "reframework", "game-bridge", "fnv"} and all(c["look_tools"] for c in known.values()),
          "connectors.json: the known connectors, each with look-only tools")
    try:
        run.build_learn("Pretend Quest", connector="nope")
        check(False, "runner --learn refuses an unknown connector")
    except SystemExit:
        check(True, "runner --learn refuses an unknown connector")

    print("learn_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
