"""standalone_test.py - the whole job with NO AI (OPT-038/OPT-050): runner/standalone.py drives the toolbox against the
pretend game by fixed rules: the tour ends done, the result is written, the pretend game was closed by its own quit,
every save is back as it was, nothing was killed; and a pack that needs the AI is refused in plain words. It spends no
tokens. Exit 0 = pass."""
import hashlib
import json
import os
import shutil
import socket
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


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def sha_dir(d):
    return {n: hashlib.sha256(open(os.path.join(d, n), "rb").read()).hexdigest() for n in sorted(os.listdir(d))}


def main():
    import dry_run
    t = tempfile.mkdtemp(prefix="optimizer-standalone-")
    env, before = dry_run.prepare(t)
    env = dict(env)
    r = subprocess.run([sys.executable, os.path.join(ROOT, "runner", "standalone.py"), "pretend", "--target", "72"],
                       env=env, capture_output=True, text=True, timeout=1200)
    g = os.path.join(t, "optimizer", "pretend")
    tour = json.load(open(os.path.join(g, "tour.json"), encoding="utf-8"))
    box_log = open(os.path.join(g, "toolbox.log"), encoding="utf-8").read()
    check(r.returncode == 0 and tour["phase"] == "done", f"the tour ended done with no AI (exit {r.returncode}, "
                                                          f"phase {tour['phase']} {tour.get('stop_why') or ''})")
    check(os.path.isfile(os.path.join(g, "result.txt")) and "WHERE IT STARTED" in open(
        os.path.join(g, "result.txt"), encoding="utf-8").read(), "the result is written, the story in it")
    check("quit: the game's own quit" in box_log and not os.path.exists(env["OPTIMIZER_RUNNING_FILE"]),
          "the pretend game was closed by its own quit")
    check("taskkill" not in box_log.lower(), "nothing was killed")
    check(sha_dir(env["OPTIMIZER_PRETEND_SAVES"]) == before, "every save is back as it was")
    check(os.path.isfile(os.path.join(g, "agent", "standalone.log")), "what it did is in its own log")
    sys.path.insert(0, os.path.join(ROOT, "runner"))
    import standalone as S
    from engine import pack as P
    os.environ["OPTIMIZER_PACKS_DIR"] = os.path.join(ROOT, "packs")
    check(S.problems(P.load("silent-hill-2")) and any("needs the AI" in p for p in S.problems(P.load("silent-hill-2"))),
          "Silent Hill 2's pack needs the AI (its menu's Continue is a connector call): said")
    check(any("connector call the AI makes" in p for p in S.problems(P.load("fallout-ttw-vr"))),
          "Fallout's spots need a connector call: said")
    print("standalone_test: " + ("all passed" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    sys.exit(main())
