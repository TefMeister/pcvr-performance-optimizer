#!/usr/bin/env python3
"""run.py - starts the AI agent on the job, with only PCVR Performance Optimizer's toolbox and the game's connector.

    python runner/run.py <pack> [--agent claude-code] [--headset] [--target 90]
                                                                       run the job (waits until the agent ends); the
                                                                       target is the headset's refresh rate (72, 80, 90,
                                                                       100, 120 or 144; default: the pack's, else 72)
    python runner/run.py <pack> --show                                 print the command it would run, start nothing
    python runner/run.py <pack> --stop                                 the Stop button: end the agent, then quit the
                                                                       game by its own quit and put every save back
    python runner/run.py <pack> --undo                                 the Undo button: every file put back as it was
    python runner/run.py --learn "<game name>" [--notes <folder>] [--project <Lanes project>] [--connector <name>]
                                                                       "learn this game": the AI drafts a pack from the
                                                                       game's notes and folders (and a connector from
                                                                       runner/connectors.json, look-only tools), every
                                                                       guess marked; nothing is launched or changed

It writes <OPTIMIZER_DIR>/<game>/agent/mcp.json (the two servers), starts the agent in that folder with job/job.md as
its prompt, keeps everything the agent says in agent.log, and records the agent's process in run.json (the window
reads it to know a run is going, and to stop it).
"""
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from engine import pack as P  # noqa: E402
from engine import settings as C  # noqa: E402

JOB = os.path.join(ROOT, "job", "job.md")
LEARN_JOB = os.path.join(ROOT, "job", "learn.md")
SERVER = os.path.join(ROOT, "toolbox", "server.py")
HEADSET_LINE = "\n\n**This run: the person wears the real headset** (call `launch_game` with headset true).\n"
SIM_LINE = "\n\n**This run: nobody wears the headset**; the pretend headset is used.\n"


def agents():
    with open(os.path.join(HERE, "agents.json"), encoding="utf-8") as f:
        return json.load(f)


def _agent(name):
    """An agent's entry, refused in plain words when it has no command line or is not safe to run yet."""
    all_ = agents()
    if name not in all_:
        raise SystemExit(f"run: no agent '{name}' (agents.json has: {', '.join(all_)})")
    a = all_[name]
    if not a.get("cmd"):
        raise SystemExit(f"run: '{name}' has no command line yet ({a.get('note', '')})")
    if a.get("runnable") is False:
        raise SystemExit(f"run: '{name}' is not started by PCVR Performance Optimizer yet: {a.get('why_not', '')}")
    return a


def agent_dir(game):
    return os.path.join(C.game_dir(game), "agent")


def target_line(t):
    return (f"\n**This run's target: {t:g} frames a second** (the headset's refresh rate, picked by the person; the "
            "toolbox already knows it: you never change it).\n")


def last_target(game):
    """The target last picked for this game (the window shows it again), or None."""
    try:
        with open(os.path.join(C.game_dir(game), "target.json"), encoding="utf-8") as f:
            return C.target_hz(json.load(f)["target"])
    except (OSError, ValueError, KeyError, SystemExit):
        return None


def write_mcp_config(pack, target=None, profile=None):
    d = agent_dir(pack["name"])
    os.makedirs(d, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k.startswith("OPTIMIZER_")}
    env.setdefault("OPTIMIZER_DIR", C.base_dir())
    args = [SERVER, "--pack", pack["name"]] + (["--target", f"{target:g}"] if target else []) + (
        ["--headset-profile", profile] if profile else [])
    servers = {"optimizer": {"command": sys.executable, "args": args, "env": env}}
    con = pack.get("connector") or {}
    cmd = os.path.expandvars(con.get("mcp_command") or "")
    if cmd and not os.path.isfile(cmd):
        cmd = shutil.which(cmd) or ""                 # a program on PATH ("python", "dotnet")
    if con.get("mcp_name") and cmd:
        servers[con["mcp_name"]] = {"command": cmd, "args": [os.path.expandvars(a) for a in con.get("mcp_args") or []]}
    path = os.path.join(d, "mcp.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"mcpServers": servers}, f, indent=1)
    return path


def allow_patterns(pack):
    out = ["mcp__optimizer__*"]
    con = pack.get("connector") or {}
    name = con.get("mcp_name")
    if name:
        only = con.get("allow_tools")      # the connector tools the way into play needs; none named = all of them
        out += [f"mcp__{name}__{t}" for t in only] if only else [f"mcp__{name}__*"]
    return out


def _toml(v):
    """A value written the way TOML reads it (a -c override for Codex)."""
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, list):
        return "[" + ", ".join(_toml(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ", ".join(f"{json.dumps(k)} = {_toml(x)}" for k, x in v.items()) + "}"
    return json.dumps(v)


def agent_parts(a, cfg_path, allow):
    """What an agent's own config needs beyond its command line: Codex's -c overrides ({mcp_c}), Gemini's project
    settings file and server names ({servers}). Claude Code reads cfg_path as it is."""
    with open(cfg_path, encoding="utf-8") as f:
        servers = json.load(f)["mcpServers"]
    fmt = a.get("mcp_format", "claude-json")
    only = {}                                   # server -> its allowed tools (None = all)
    for pat in allow:
        _, srv, tool = pat.split("__", 2)
        only.setdefault(srv, [])
        if tool == "*":
            only[srv] = None
        elif only[srv] is not None:
            only[srv].append(tool)
    if fmt == "codex-c":
        out = []
        for name, s in servers.items():
            for key in ("command", "args", "env"):
                if s.get(key) is not None:
                    out += ["-c", f"mcp_servers.{name}.{key}={_toml(s[key])}"]
            if only.get(name):
                out += ["-c", f"mcp_servers.{name}.enabled_tools={_toml(only[name])}"]
        return {"{mcp_c}": out}
    if fmt == "gemini-settings":
        gs = {"mcpServers": {}, "mcp": {"allowed": list(servers)}}
        for name, s in servers.items():
            e = {k: s[k] for k in ("command", "args", "env") if s.get(k) is not None}
            if only.get(name):
                e["includeTools"] = only[name]
            gs["mcpServers"][name] = e
        d = os.path.join(os.path.dirname(cfg_path), ".gemini")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "settings.json"), "w", encoding="utf-8") as f:
            json.dump(gs, f, indent=1)
        return {"{servers}": ",".join(servers)}
    return {}


def _expand(cmd, rep):
    out = []
    for x in cmd:
        v = rep.get(x, x)
        out += v if isinstance(v, list) else [v]
    return out


def build(pack_name, agent="claude-code", headset=False, target=None, profile=None):
    """(the command, the prompt) for one run; nothing is started."""
    pack = P.load(pack_name)
    if profile:
        from engine import headsets as H
        H.get(profile)
    picked = C.target_hz(target) if target is not None else None      # the toolbox is told only a picked one
    target = picked or float(pack.get("target", C.DEFAULT_TARGET_FPS))
    if profile:
        H.check_target(profile, target)
    a = _agent(agent)
    program = shutil.which(a.get("program", "")) or a.get("program", "")
    cfg, allow = write_mcp_config(pack, picked, profile), allow_patterns(pack)
    rep = {"{program}": program, "{mcp_config}": cfg, "{allow}": ",".join(allow)}
    rep.update(agent_parts(a, cfg, allow))
    cmd = _expand(a["cmd"], rep)
    with open(JOB, encoding="utf-8") as f:
        prompt = f.read() + (HEADSET_LINE if headset else SIM_LINE) + target_line(target) + (
            f"**This run is tuned for a {H.get(profile)['label']}** (picked by the person; the toolbox knows it).\n"
            if profile else "")
    return cmd, prompt


def connectors():
    with open(os.path.join(HERE, "connectors.json"), encoding="utf-8") as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


def build_learn(name, agent="claude-code", notes=None, project=None, connector=None):
    """(the command, the prompt, the folder) for a "learn this game" run: the read-only learn toolbox, and a live
    connector's look-only tools when one is named. Nothing is started."""
    a = _agent(agent)
    slug = C.slug(name)
    d = os.path.join(C.base_dir(), "drafts", slug + "-agent")
    os.makedirs(d, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k.startswith("OPTIMIZER_")}
    env.setdefault("OPTIMIZER_DIR", C.base_dir())
    args = [SERVER, "--learn", name] + (["--notes", os.path.abspath(notes)] if notes else []) + (
        ["--project", project] if project else [])
    servers = {"optimizer": {"command": sys.executable, "args": args, "env": env}}
    allow = ["mcp__optimizer__*"]
    if connector:
        known = connectors()
        if connector not in known:
            raise SystemExit(f"run: no connector '{connector}' (known: {', '.join(known)})")
        c = known[connector]
        cmd = os.path.expandvars(c["command"])
        cmd = cmd if os.path.isfile(cmd) else (shutil.which(cmd) or "")
        if not cmd:
            raise SystemExit(f"run: the connector {c['label']} is not on this PC ({c['get']})")
        servers[connector] = {"command": cmd, "args": [os.path.expandvars(x) for x in c.get("args") or []]}
        allow += [f"mcp__{connector}__{t}" for t in c["look_tools"]]
    cfg = os.path.join(d, "mcp.json")
    with open(cfg, "w", encoding="utf-8") as f:
        json.dump({"mcpServers": servers}, f, indent=1)
    program = shutil.which(a.get("program", "")) or a.get("program", "")
    rep = {"{program}": program, "{mcp_config}": cfg, "{allow}": ",".join(allow)}
    rep.update(agent_parts(a, cfg, allow))
    cmd = _expand(a["cmd"], rep)
    with open(LEARN_JOB, encoding="utf-8") as f:
        prompt = f.read() + f"\n\n**The game to learn: {name}** (its draft pack will be named '{slug}')." + (
            f" Its live connector is given to you: {connector} (look-only tools)." if connector else
            " No live connector is given for this run.") + "\n"
    return cmd, prompt, d


def learn(name, agent, notes, project, connector):
    cmd, prompt, d = build_learn(name, agent, notes, project, connector)
    with open(os.path.join(d, "agent.log"), "a", encoding="utf-8") as log:
        log.write(f"\n==== {time.strftime('%Y-%m-%d %H:%M:%S')} learn {name} with {agent}\n")
        log.flush()
        p = subprocess.Popen(cmd, cwd=d, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT, text=True,
                             encoding="utf-8")
        p.stdin.write(prompt)
        p.stdin.close()
        code = p.wait()
        log.write(f"\n==== the agent ended ({code})\n")
    print(f"the draft (if the AI wrote one): {os.path.join(C.base_dir(), 'drafts', C.slug(name), 'pack.json')}")
    return code


def _run_file(game):
    return os.path.join(agent_dir(game), "run.json")


def run(pack_name, agent, headset, target=None, profile=None):
    cmd, prompt = build(pack_name, agent, headset, target, profile)
    d = agent_dir(pack_name)
    if target is not None:
        with open(os.path.join(C.game_dir(pack_name), "target.json"), "w", encoding="utf-8") as f:
            json.dump({"target": C.target_hz(target), "profile": profile}, f)
    log = open(os.path.join(d, "agent.log"), "a", encoding="utf-8")
    log.write(f"\n==== {time.strftime('%Y-%m-%d %H:%M:%S')} {agent} {'headset' if headset else 'pretend headset'}"
              f"{f', target {float(target):g}' if target else ''}\n")
    log.flush()
    p = subprocess.Popen(cmd, cwd=d, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8")
    with open(_run_file(pack_name), "w", encoding="utf-8") as f:
        json.dump({"pid": p.pid, "agent": agent, "headset": headset, "started": time.time(), "runner": os.getpid()}, f)
    p.stdin.write(prompt)
    p.stdin.close()
    code = p.wait()
    log.write(f"\n==== the agent ended ({code})\n")
    log.close()
    try:
        os.remove(_run_file(pack_name))
    except OSError:
        pass
    return code


def stop_guided(pack_name):
    """Stop in guided mode (OPT-070): the person's game is theirs, never closed by the app. The step is cleared and the
    tour marked stopped; every file is put back now if the game is closed, else after the person closes it (Undo)."""
    from engine import finish as F
    from engine import guide as GD
    from engine import pack as P
    from engine import tour as T
    from engine import settings as C
    pack = P.load(pack_name)
    GD.clear(pack["name"])
    try:
        T.stop(pack["name"], "the Stop button")
        F.result(pack["name"])
    except SystemExit:
        pass
    if C.game_running(P.exe_path(pack) or pack["exe"]):
        print("stopped. Your game is still running: close the game, then press Undo to put every file back")
    else:
        for line in F.undo(pack["name"]):
            print(line)
        print("stopped, every file put back")
    try:                       # 2026-12-14: the window read the old progress ("visiting") and kept Start grey
        from toolbox import tools
        tools.write_progress(tools.Box(pack["name"]), last="stopped")
    except (SystemExit, OSError, ValueError):
        pass
    return 0


def stop(pack_name):
    """The Stop button: the agent is ended first (it is our own helper, not the game), then the toolbox's own stop
    quits the game by its own quit and puts every save back. A guided run (OPT-070) never closes the game."""
    guided = False
    try:
        with open(_run_file(pack_name), encoding="utf-8") as f:
            r = json.load(f)
        guided = r.get("kind") == "guided"
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(r["pid"]), "/T", "/F"], capture_output=True)
        else:
            os.kill(r["pid"], 15)
        os.remove(_run_file(pack_name))
    except (OSError, ValueError, KeyError):
        pass
    if guided:
        return stop_guided(pack_name)
    from toolbox import tools
    res, _ = tools.call(tools.Box(pack_name), "stop", {"why": "the Stop button"})
    print(res["say"])
    return 0


def _opt(argv, name):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None


def main(argv):
    if "--learn" in argv:
        try:
            if "--show" in argv:
                cmd, _, _ = build_learn(_opt(argv, "--learn"), _opt(argv, "--agent") or "claude-code",
                                        _opt(argv, "--notes"), _opt(argv, "--project"), _opt(argv, "--connector"))
                print(" ".join(f'"{c}"' if (" " in c or not c) else c for c in cmd))
                return 0
            return learn(_opt(argv, "--learn"), _opt(argv, "--agent") or "claude-code", _opt(argv, "--notes"),
                         _opt(argv, "--project"), _opt(argv, "--connector"))
        except SystemExit as e:
            print(e)
            return 2
    if not argv or argv[0].startswith("-"):
        print(__doc__.strip())
        return 2
    pack = argv[0]
    agent = argv[argv.index("--agent") + 1] if "--agent" in argv else "claude-code"
    target = argv[argv.index("--target") + 1] if "--target" in argv and argv.index("--target") + 1 < len(argv) else None
    profile = _opt(argv, "--headset-profile")
    if "--last-target" in argv:                 # the window asks which target was picked last for this game
        t = last_target(pack)
        print(f"{t:g}" if t else "")
        return 0
    if "--stop" in argv:
        return stop(pack)
    if "--undo" in argv:
        from engine import finish as F
        for line in F.undo(pack):
            print(line)
        return 0
    if "--show" in argv:
        cmd, _ = build(pack, agent, "--headset" in argv, target, profile)
        print(" ".join(f'"{c}"' if (" " in c or not c) else c for c in cmd))
        return 0
    try:
        return run(pack, agent, "--headset" in argv, target, profile)
    except SystemExit as e:
        print(e)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
