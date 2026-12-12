"""share.py - "help improve PCVR Performance Optimizer by sharing this tour" (OPT-031, Tefa 2026-12-12: "is there a way to
put like a 'help improve the optimizer by sharing the logs with the developer' button or option there, and when ticked
or submitted, people can send us their stuff that gold digger can look at?").

Opt-in and in the open: nothing leaves the PC by itself. The window shows the person the exact report, then opens a
ready-filled GitHub issue in their browser; THEY press Submit there (a GitHub account, no server of ours, no e-mail).
The report is text only and short: the result (where it started, what helped, before and after), the costs table, the
headset and the PC's parts. Taken out before it is shown: the Windows login, the home folder, the PC's name, e-mail
addresses, and any path under a user folder.

The other end (tools/collect_reports.py, run by the Keeper round): issues titled "[tour report]" are copied onto Gold
Digger's shelf "optimizer-shared" for that game, thanked and closed.

    python -m engine.cli share <pack>          print the report as it would be sent
    python -m engine.cli share <pack> --url    the GitHub address that opens it ready to send
"""
import getpass
import os
import re
import urllib.parse

from engine import pcinfo
from engine import settings as C

REPO = "TefMeister/pcvr-performance-optimizer"
TITLE = "[tour report] {game}, {target} frames a second"
MAX_CHARS = 6000              # a prefilled GitHub address stays well under the browsers' limits
LABEL = "tour-report"


def scrub(text):
    """The login, the home folder, the PC's name, e-mail addresses and user-folder paths taken out."""
    home = os.path.expanduser("~")
    words = set()
    for w in (os.environ.get("USERNAME"), os.environ.get("USER"), os.environ.get("COMPUTERNAME"),
              os.path.basename(home)):
        if w and len(w) >= 3:
            words.add(w)
    try:
        words.add(getpass.getuser())
    except Exception:  # noqa: BLE001  (no user name to find: nothing to take out)
        pass
    for p in sorted({home, home.replace("\\", "/"), home.replace("\\", "\\\\")}, key=len, reverse=True):
        text = text.replace(p, "~")
    text = re.sub(r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"']+", "~", text)
    text = re.sub("/" + r"home/[^/\s\"']+", "~", text)        # a Linux home folder (written so, not as a path)
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<e-mail taken out>", text)
    for w in sorted(words, key=len, reverse=True):
        text = re.sub(re.escape(w), "<name taken out>", text, flags=re.I)
    return text


def report(game):
    """(title, body) of the newest tour of this game, scrubbed and cut to MAX_CHARS."""
    from engine import tour as T
    tour = T.load(game)
    path = os.path.join(C.game_dir(game), "result.txt")
    result = open(path, encoding="utf-8").read() if os.path.isfile(path) else "(no result written)"
    card = os.path.join(C.game_dir(game), "tours", tour.get("stamp") or "", "costs.tsv")
    costs = open(card, encoding="utf-8").read() if os.path.isfile(card) else ""
    head = [f"Game pack: {tour.get('pack')} (Lanes project: {tour.get('lanes_prefix') or '-'})",
            f"Tour: {tour.get('stamp')}, finished in phase {tour.get('phase')}",
            f"Headset: {tour.get('headset_profile') or 'no profile'}, "
            + ("worn" if tour.get("headset") else "the pretend headset")]
    body = "\n".join(head) + "\n\n## The result\n\n```\n" + result.strip() + "\n```\n"
    if costs:
        body += "\n## What each change cost (costs.tsv)\n\n```\n" + costs.strip() + "\n```\n"
    body += ("\n*Sent by hand from PCVR Performance Optimizer's Share button. Only what is above is sent; the "
             "login, home folder, PC name and e-mail addresses were taken out.*\n")
    body = scrub(body)
    # the PC's parts after the name scrub: part names hold no login, and a PC named like a part ("GeForce", say) would blank them
    pc = "PC:\n" + "\n".join(pcinfo.lines())
    pc = re.sub(r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"']+", "~", pc)
    i = body.index("\n\n## The result")
    body = body[:i] + "\n" + pc + body[i:]
    if len(body) > MAX_CHARS:
        body = body[:MAX_CHARS - 80].rstrip() + "\n```\n\n(cut to fit: the rest stays on the PC)\n"
    title = TITLE.format(game=tour.get("pack"), target=f"{tour.get('target', 72):g}")
    return title, body


def url(title, body):
    q = urllib.parse.urlencode({"title": title, "body": body, "labels": LABEL})
    return f"https://github.com/{REPO}/issues/new?{q}"
