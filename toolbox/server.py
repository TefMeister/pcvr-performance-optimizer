#!/usr/bin/env python3
"""server.py - PCVR Performance Optimizer's toolbox as an MCP server (stdio; JSON-RPC 2.0, one message per line, written by hand so
nothing needs installing beyond Python).

    python toolbox/server.py --pack <game pack> [--target <72|80|90|100|120|144>]
    python toolbox/server.py --learn <game name> [--notes <folder>] [--project <Lanes project>]
                                                    the read-only "learn this game" toolbox (toolbox/learn.py)

One server serves one game. Methods: initialize, notifications/initialized, ping, tools/list, tools/call. Every tool
returns one text block holding JSON with a "say" line in plain words; a refusal is an error result (isError) whose
"say" is the reason. Nothing is ever written to stdout but the protocol's own messages.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from engine import settings as C  # noqa: E402
from toolbox import tools  # noqa: E402

PROTOCOL = "2025-06-18"
VERSION = "0.1.0"


def send(msg):
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()


def reply(mid, result=None, error=None):
    m = {"jsonrpc": "2.0", "id": mid}
    if error:
        m["error"] = error
    else:
        m["result"] = result
    send(m)


def _opt(argv, name):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None


def main(argv):
    learn = _opt(argv, "--learn")
    if not learn and not _opt(argv, "--pack"):
        sys.stderr.write("usage: server.py --pack <game pack> | --learn <game name>\n")
        return 2
    for stream in (sys.stdin, sys.stdout):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    if learn:
        from toolbox import learn as LN
        box, table, caller = LN.Learner(learn, _opt(argv, "--notes"), _opt(argv, "--project")), LN.TOOLS, LN.call
        intro = "PCVR Performance Optimizer's read-only toolbox for drafting a new game's pack. Follow job/learn.md."
    else:
        box = tools.Box(_opt(argv, "--pack"), target=_opt(argv, "--target"), profile=_opt(argv, "--headset-profile"))
        table, caller = tools.TOOLS, tools.call
        intro = "PCVR Performance Optimizer's toolbox for one game. Follow job/job.md: call next_step and do what it says, one tool at a time."
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            reply(None, error={"code": -32700, "message": "not JSON"})
            continue
        mid, method = msg.get("id"), msg.get("method", "")
        params = msg.get("params") or {}
        if mid is None:                       # a notification: no answer
            continue
        if method == "initialize":
            reply(mid, {"protocolVersion": params.get("protocolVersion") or PROTOCOL,
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "optimizer", "version": VERSION},
                        "instructions": intro})
        elif method == "ping":
            reply(mid, {})
        elif method == "tools/list":
            reply(mid, {"tools": [{"name": n, "description": d, "inputSchema": s}
                                  for n, (d, s) in table.items()]})
        elif method == "tools/call":
            res, err = caller(box, params.get("name", ""), params.get("arguments") or {})
            reply(mid, {"content": [{"type": "text", "text": json.dumps(res)}], "isError": bool(err)})
        else:
            reply(mid, error={"code": -32601, "message": f"no method {method}"})
    return 0


if __name__ == "__main__":
    C.base_dir()
    sys.exit(main(sys.argv[1:]))
