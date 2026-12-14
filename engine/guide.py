"""guide.py - guided mode's prompt exchange (OPT-070, Tefa 2026-12-12: "only user at the controls, no robot ... user
then follows instructions like - start game and get into level, then press button "DONE" ... asks the user to close
the game - when closed press "CLOSED" and so on, walk the user through every step").

The runner writes <game>/guide.json (the step line, a why line, the buttons); the window shows it and writes
<game>/guide-answer.json ({"id", "button"}) when a button is pressed. A press is checked before it counts: DONE needs
fresh frames from the game, CLOSED needs the game gone; a refused press puts the reason on the why line.

OPT-073 (Tefa 2026-12-12: "the optimzer must have a button that says frozen/crashed, so it knows that the data is void
and has to be measured again from the start of the game"): the window's Frozen / crashed button, shown at every step,
writes <game>/guide-frozen.json ({"at": seconds}); the runner throws the run's readings away and starts over.
"""
import json
import os
import time
import uuid

from engine import read as R
from engine import settings as C

FRESH_S = 3                    # a meter reading older than this is not "the game is drawing now"


def _paths(game):
    d = C.game_dir(game)
    return os.path.join(d, "guide.json"), os.path.join(d, "guide-answer.json")


def _frozen_path(game):
    return os.path.join(C.game_dir(game), "guide-frozen.json")


def frozen(game, after):
    """True when Frozen / crashed was pressed later than `after` (the run's start, or the last press handled)."""
    try:
        with open(_frozen_path(game), encoding="utf-8") as f:
            return float(json.load(f).get("at") or 0) > after
    except (OSError, ValueError, TypeError, AttributeError):
        return False


def clear_frozen(game):
    _remove(_frozen_path(game))


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    for _ in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:           # the window is reading it this moment
            time.sleep(0.05)
    os.replace(tmp, path)


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def ask(game, line, why="", buttons=("DONE",)):
    """Show a step with its buttons; returns the prompt's id."""
    prompt, answer_path = _paths(game)
    _remove(answer_path)
    pid = uuid.uuid4().hex[:12]
    _write(prompt, {"id": pid, "line": line, "why": why, "buttons": list(buttons), "since": time.time()})
    return pid


def say(game, line, why=""):
    """An information step (measuring, all done): no button."""
    return ask(game, line, why, [])


def answer(game, prompt_id):
    _, answer_path = _paths(game)
    try:
        with open(answer_path, encoding="utf-8") as f:
            a = json.load(f)
    except (OSError, ValueError):
        return None
    return a.get("button") if a.get("id") == prompt_id else None


def _set_why(game, prompt_id, why):
    prompt, answer_path = _paths(game)
    try:
        with open(prompt, encoding="utf-8") as f:
            p = json.load(f)
    except (OSError, ValueError):
        return
    if p.get("id") == prompt_id:
        p["why"] = why
        _write(prompt, p)
    _remove(answer_path)


def wait(game, prompt_id, check=None, stop_check=None):
    """The accepted button, or None when stop_check() turns true. A refused press shows its reason and waits on."""
    while True:
        if stop_check and stop_check():
            return None
        b = answer(game, prompt_id)
        if b is not None:
            why = check(b) if check else None
            if why is None:
                return b
            _set_why(game, prompt_id, why)
        time.sleep(C.GUIDE_POLL_S)


def clear(game):
    for p in _paths(game):
        _remove(p)
    clear_frozen(game)


def frames_fresh(exe):
    """None when the game is drawing to the headset now (a fresh meter reading with frames), else what is missing."""
    live = R.read_live(os.path.splitext(os.path.basename(exe))[0]) or {}
    if live.get("_age_s", 99) < FRESH_S and (live.get("fps") or 0) > 0:
        return None
    return "the game is not drawing to the headset yet: get into the level with the headset picture showing"


CLOSED_SURE_S = 2.0           # gone, and still gone this much later (a closing game can linger a moment)


def closed(exe):
    """None when the game has really gone: its program, anything else running from its folder (crash reporter,
    helpers), and still gone CLOSED_SURE_S later, so its taskbar icon has gone too (Tefa 2026-12-14)."""
    if C.game_running(exe):
        return "the game is still running (its icon is still on the taskbar): close it first, then press CLOSED"
    left = C.folder_processes(os.path.dirname(exe or ""))
    if left:
        return (f"{', '.join(left)} from the game's folder is still running: wait for it to close (or close it), "
                "then press CLOSED")
    if os.environ.get("OPTIMIZER_FAKE_RUNNING") is None:
        time.sleep(CLOSED_SURE_S)
        if C.game_running(exe) or C.folder_processes(os.path.dirname(exe or "")):
            return "the game is still closing: wait until its icon has left the taskbar, then press CLOSED"
    return None
