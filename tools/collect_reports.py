#!/usr/bin/env python3
"""collect_reports.py - the other end of the Share button (OPT-031): tour reports people sent as GitHub issues are put
on Gold Digger's shelf for their game, thanked and closed. Run by the Keeper round (or by hand); needs `gh` signed in
with rights on the repo, and Lanes' Gold Digger (gd.py) for the shelving.

    python tools/collect_reports.py [--dry]     --dry: say what it would do, change nothing

A report is an open issue whose title starts "[tour report]". Its text is saved as
<Gold Digger>/<project>/optimizer-shared/... through `gd.py add <project> <file> --shelf optimizer-shared`, where the
project is the "Lanes project:" the report names (else "optimizer-shared" itself). Then a short thank-you comment and
the issue is closed. A report that cannot be shelved is left open and said.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

REPO = "TefMeister/pcvr-performance-optimizer"
THANKS = ("Thank you! Your tour report is saved for the next versions' tuning (Gold Digger reads it with the others). "
          "Closing this as received.")


def gh(*args):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("collect_reports: gh " + " ".join(args[:3]) + ": " + (r.stderr or r.stdout).strip()[:300])
    return r.stdout


def gd():
    home = os.path.expanduser("~")
    import glob
    cands = [os.path.join(home, "github-backups", "_lanes-next-wt", "plugins", "lanes", "tools", "gd.py")]
    cands += sorted(glob.glob(os.path.join(home, ".claude", "plugins", "cache", "lanes-plugin", "lanes", "*", "tools",
                                           "gd.py")), reverse=True)
    return next((c for c in cands if os.path.isfile(c)), None)


def main(argv):
    dry = "--dry" in argv
    fake = os.environ.get("OPTIMIZER_FAKE_ISSUES")          # tests: a file of issues instead of GitHub
    issues = json.load(open(fake, encoding="utf-8")) if fake else json.loads(
        gh("issue", "list", "-R", REPO, "--state", "open", "--limit", "100", "--json", "number,title,body,createdAt"))
    reports = [i for i in issues if i["title"].lower().startswith("[tour report]")]
    if not reports:
        print("collect_reports: no tour report waiting")
        return 0
    tool = gd()
    for i in reports:
        m = re.search(r"Lanes project:\s*([\w.-]+)", i["body"] or "")
        project = m.group(1) if m and m.group(1) != "-" else "optimizer-shared"
        name = f"tour-report-{i['number']}.md"
        if dry:
            print(f"would shelve #{i['number']} ({i['title']}) for {project}, thank and close it")
            continue
        if not tool:
            print(f"#{i['number']}: Gold Digger is not on this PC: left open")
            continue
        d = tempfile.mkdtemp(prefix="tour-report-")
        path = os.path.join(d, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"# {i['title']}\n\nIssue #{i['number']}, {i['createdAt']}\n\n{i['body'] or ''}\n")
        r = subprocess.run([sys.executable, tool, "add", project, path, "--shelf", "optimizer-shared"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(f"#{i['number']}: Gold Digger did not take it: left open ({(r.stderr or r.stdout).strip()[:200]})")
            continue
        gh("issue", "comment", str(i["number"]), "-R", REPO, "--body", THANKS)
        gh("issue", "close", str(i["number"]), "-R", REPO)
        print(f"#{i['number']}: shelved for {project}, thanked, closed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
