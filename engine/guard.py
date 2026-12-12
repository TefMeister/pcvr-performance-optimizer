"""guard.py - the stepping guard (OPT-008): a setting that adds jitter or eye lag is refused even when it is faster.

Tefa's rules: "jittery" means stepped (a quick jump while moving slowly: a RATE fault, not shake, not frame rate), and
eye lag (the two eyes showing two different game moments) is never fixed by trading it for speed. Three parts:

  1. A setting the pack marks "adds_eye_lag": true or "adds_jitter": true (alternate-eye rendering, a frame-generation
     switch, an async-timewarp style knob) is NEVER a lever: the tour does not touch it, and the result says why.
  2. After every change the tour compares the frame pacing before and after (read.summarize's uneven_pct: how often a
     frame took a very different time from the one before). If it rose by GUARD_UNEVEN_PTS points or more, the change
     is refused: put back at once and never tried again, even when the frame rate went up.
  3. When Lanes' BeG0nE is on this PC, its Camera Jitter verdict for the run (it files one when a VR session ends) is
     quoted in the result; it is not used to judge single changes (a report comes only once the game has closed).
"""
import os
import subprocess
import sys

from engine import settings as C


def never_lever(k):
    """Why this setting is never changed by the tour, or None."""
    if k.get("adds_eye_lag"):
        return "it puts the two eyes at different moments (eye lag)"
    if k.get("adds_jitter"):
        return "it makes motion stepped (jitter)"
    return None


def stepped(before, after):
    """(True, why) when a change made the frames uneven by GUARD_UNEVEN_PTS points or more; (False, None) otherwise.
    No pacing numbers on either side: not judged (False)."""
    b = ((before or {}).get("summary") or {}).get("uneven_pct")
    a = ((after or {}).get("summary") or {}).get("uneven_pct")
    if a is None or b is None:
        return False, None
    if a - b >= C.GUARD_UNEVEN_PTS:
        return True, f"uneven frames rose from {b:g}% to {a:g}% (stepped motion)"
    return False, None


def begone_line(lanes_prefix):
    """BeG0nE's Camera Jitter verdict for the game's newest session, in one line, or None (no Lanes, no report)."""
    if not lanes_prefix or os.environ.get("OPTIMIZER_NO_BEGONE"):
        return None
    home = os.path.expanduser("~")
    cands = [os.path.join(home, "github-backups", "_lanes-next-wt", "plugins", "lanes", "tools", "begone.py")]
    import glob
    cands += sorted(glob.glob(os.path.join(home, ".claude", "plugins", "cache", "lanes-plugin", "lanes", "*", "tools",
                                           "begone.py")), reverse=True)
    tool = next((c for c in cands if os.path.isfile(c)), None)
    if not tool:
        return None
    try:
        r = subprocess.run([sys.executable, tool, "report", "camera-jitter", "latest", "--game", lanes_prefix],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    for line in r.stdout.splitlines():
        if line.strip().startswith("- quality:"):
            return "BeG0nE Camera Jitter, the newest session: " + line.strip()[2:].replace("**", "")
    return None
