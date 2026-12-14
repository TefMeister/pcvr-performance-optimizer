"""finish.py - the end of a tour: write every setting to where the game keeps it (apply), check after the next start
that the game did not throw them away (check_applied), the result in plain words (result, also result.txt), and undo.

Apply runs only with the game closed: a running game can write its own settings file over ours when it quits (Silent
Hill 2 does). A setting that lives only while the game runs (keep: null) is never counted as applied: the result says
it holds only while it is re-applied.
"""
import json
import os
import time

from engine import guard as GD
from engine import knobs as K
from engine import read as R
from engine import settings as C
from engine import tour as T

LOOKS = {0: "nothing you can see", 1: "a little", 2: "some", 3: "a lot"}


def _kept(k):
    return K.kept(k)


def _value(k, i):
    return K.shown(k, k["steps"][i])


def needs_write(game):
    """Would apply() write any file? (No: every setting is where it started, measured-only, a launch choice or a
    live-only value.) Guided mode (OPT-070) then does not ask the person to close the game."""
    tour = T.load(game)
    for k in tour["knobs"]:
        i = tour["levels"].get(k["id"])
        if i is None or k.get("report_only") or k.get("kind") == "launch_choice" or k.get("keep") is None:
            continue
        if i != tour["start"].get(k["id"]) or k["id"] in tour.get("not_taken", []):
            return True
    return False


def apply(game):
    tour = T.load(game)
    if C.game_running(tour["exe"]) and needs_write(game):
        return ["the game is still running: close it by its own quit first, then apply "
                "(it could write its own settings over ours as it quits)"]
    lines, applied = [], {}
    for k in tour["knobs"]:
        i = tour["levels"].get(k["id"])
        if i is None:
            lines.append(f"{k['label']}: not known, left as it is")
            continue
        val = str(k["steps"][i])
        if k.get("report_only"):
            lines.append(f"{k['label']}: measured only, left as it was (you decide: the result says what it costs)")
            continue
        if k.get("kind") == "launch_choice":
            lines.append(f"{k['label']}: {_value(k, i)} was the fastest; The Optimizer never changes your PC's VR "
                         "runtime: choose it in your own VR software to keep it")
            continue
        if k.get("keep") is None:
            lines.append(f"{k['label']}: {_value(k, i)} holds only while you re-apply it (the game forgets it at its "
                         f"next start)")
            continue
        if k["id"] in tour.get("not_taken", []):          # the file was changed, the game did not take it: back
            K.set_value(_kept(k), val, {"exe": tour["exe"]}, game)
            lines.append(f"{k['label']}: {_value(k, i)} (put back: the game did not take the change)")
            continue
        if i == tour["start"].get(k["id"]):
            lines.append(f"{k['label']}: {_value(k, i)} (unchanged)")
            continue
        K.set_value(_kept(k), val, {"exe": tour["exe"]}, game)
        applied[k["id"]] = val
        lines.append(f"{k['label']}: {_value(k, i)} (written to where the game keeps it)")
    tour["applied"] = applied
    tour["apply_lines"] = lines
    tour["begone"] = GD.begone_line(tour.get("lanes_prefix"))     # the game has closed: its session report is filed
    tour["phase"] = "done"
    T.save(game, tour)
    return lines


def check_applied(game):
    """After the game's next start: every applied setting read back. A setting the game put back 'did not stick'."""
    tour = T.load(game)
    knobs = {k["id"]: k for k in tour["knobs"]}
    lines = []
    for kid, val in (tour.get("applied") or {}).items():
        k = knobs[kid]
        now = K.get_value(_kept(k), {"exe": tour["exe"]})
        if K.step_index(k, now) != K.step_index(k, val):
            lines.append(f"{k['label']} did not stick: the game put it back to {K.shown(k, now)} at its start")
        else:
            lines.append(f"{k['label']}: stuck at {K.shown(k, val)}")
    tour["check_lines"] = lines
    T.save(game, tour)
    return lines


def _rank_key(tour, sid):
    last = tour["spots"][sid].get("last")
    if not last:
        return (float("inf"), 0)
    return (last["summary"]["low1_fps"], -last["summary"]["late_pct"])


def result(game):
    tour = T.load(game)
    lines = [f"PCVR Performance Optimizer: {tour['pack']}, {time.strftime('%Y-%m-%d %H:%M')}",
             f"Target: {tour['target']:g} frames a second ("
             + ("the refresh rate picked in the window" if tour.get("target_picked") else "the game pack's own")
             + f"). Finished in phase: {tour['phase']}"
             + (f" ({tour['stop_why']})" if tour.get("stop_why") else "")]
    slow = sorted({e["last"]["summary"]["hz"] for e in tour["spots"].values() if (e.get("last") or {}).get("summary")
                   and e["last"]["summary"].get("hz") and e["last"]["summary"]["hz"] < tour["target"] - 0.5})
    if slow:
        lines.append(f"  ! the headset ran at {slow[0]:.0f} Hz, below the {tour['target']:g} picked: it cannot show more "
                     f"frames than that, so every spot was judged against {slow[0]:.0f}. Set the headset (or the pretend "
                     f"headset) to {tour['target']:g} Hz to tune for that rate.")
    lines.append("")
    lines += story_lines(tour)
    measured = [sid for sid, e in tour["spots"].items() if e.get("last") and e["status"] == "done"]
    lines.append("The spots now, worst first:")
    for n, sid in enumerate(sorted(measured, key=lambda s: _rank_key(tour, s)), 1):
        mark = "  (the tuning spot)" if sid == tour.get("tuning_spot") else ""
        lines.append(f"  {n}. {T.spot_words(tour, sid)}{mark}")
    lines.append("")
    if tour.get("rules"):
        lines.append("This game's rules (kept: the tour never goes past them):")
        lines += [f"  - {r}" for r in tour["rules"]]
        lines.append("")
    lines.append("The settings (start -> now), and what each costs in looks:")
    for k in tour["knobs"]:
        i, s = tour["levels"].get(k["id"]), tour["start"].get(k["id"])
        if i is None:
            continue
        move = f"{_value(k, s)} -> {_value(k, i)}" if s is not None and s != i else f"{_value(k, i)} (unchanged)"
        lines.append(f"  {k['label']}: {move}; costs in looks: {LOOKS.get(int(k.get('shows', 0)), '?')}")
    for ln in tour.get("apply_lines") or []:
        if "holds only while" in ln:
            lines.append(f"  ! {ln}")
    for ln in tour.get("check_lines") or []:
        if "did not stick" in ln:
            lines.append(f"  ! {ln}")
    knobs_by = {k["id"]: k for k in tour["knobs"]}
    for g in tour.get("guarded") or []:
        lines.append(f"  ! {knobs_by[g['knob']]['label']}: a {'raise' if g['dir'] == 'raise' else 'lowering'} was "
                     f"refused by the stepping guard ({g['why']}) and put back")
    for k in tour["knobs"]:
        why = GD.never_lever(k)
        if why:
            lines.append(f"  {k['label']}: never changed: {why}")
    lines += methods_lines(tour)
    lines += survey_lines(tour)
    cpu = [sid for sid in tour.get("processor") or [] if tour["spots"].get(sid, {}).get("last")]
    if cpu:
        lines += ["", "The processor is the limit here, so settings can't fix these:"]
        for sid in cpu:
            label = tour["spots"][sid].get("label") or sid
            lines.append(f"  {label}: short by {T.short_by_ms(tour, sid)} ms on its slowest frames")
    lost = [(sid, e) for sid, e in tour["spots"].items() if e["status"] in ("unreachable", "unsafe")]
    if lost:
        lines += ["", "Not measured:"]
        lines += [f"  {T.spot_words(tour, sid)}" for sid, _ in lost]
    any_gpu = any((e.get("last") or {}).get("gpu") for e in tour["spots"].values())
    lines += headset_lines(tour)
    lines += ["", "Measured with:",
              "  the frame meter (every frame the game handed to the headset)",
              "  " + ("the graphics card's load (nvidia-smi)" if any_gpu else
                      "no graphics-card numbers (nvidia-smi was not here): a card limit could not be told from a "
                      "processor one"),
              "  " + ("the real headset, worn" if tour.get("headset") else
                      "the pretend headset (OpenXR Simulator): its frame rate is close to, not the same as, a real "
                      "headset's"),
              "  " + (tour.get("connector_say") or "the connector's own cost was not measured")]
    if tour.get("begone"):
        lines.append("  " + tour["begone"])
    os.makedirs(C.game_dir(game), exist_ok=True)
    with open(os.path.join(C.game_dir(game), "result.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    if tour["phase"] in ("done", "stopped"):
        with open(os.path.join(C.game_dir(game), "end.json"), "w", encoding="utf-8") as f:
            json.dump(end_summary(tour), f, indent=1)
    if tour["phase"] in ("done", "stopped") and not tour.get("shelved"):       # OPT-009: once per tour
        from engine import shelve as SH
        tour["shelved"] = SH.shelve(game, tour)
        T.save(game, tour)
        lines.append("  " + tour["shelved"])
        with open(os.path.join(C.game_dir(game), "result.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        from engine import shelve as SH2
        SH2.card(game, tour)                     # the card's copy of result.txt holds the shelf line too
    elif tour.get("shelved"):
        lines.append("  " + tour["shelved"])
    return lines


BIG_GAIN_FPS = 2.0            # a change worth at least this many frames a second ...
BIG_GAIN_SHARE = 0.25         # ... and at least this share of all the gains is a "biggest contributor"


def end_summary(tour):
    """The little end window (Tefa 2026-12-14: "a clear and simple window that pops up in the end with just the
    settings that were changed and from what to what ... the beginning framerate and final fps, and tells the user
    plainly in 2 categories what are the biggest contributors and what are small gains")."""
    knobs = {k["id"]: k for k in tour["knobs"]}
    changed = []
    for k in tour["knobs"]:
        i, s = tour["levels"].get(k["id"]), tour["start"].get(k["id"])
        if i is not None and s is not None and i != s and not k.get("report_only"):
            changed.append({"label": k["label"], "from": _value(k, s), "to": _value(k, i)})
    sid = tour.get("tuning_spot") or next((x for x, e in tour["spots"].items() if e.get("first")), None)
    e = tour["spots"].get(sid) or {}
    first = (e.get("first") or {}).get("summary") or {}
    last = (e.get("last") or {}).get("summary") or {}
    gains = {}
    ch = tour.get("changes") or []
    for n, c in enumerate(ch):
        if c.get("dir") not in ("lower", "raise") or not c.get("after") or not c.get("before"):
            continue
        res = str(c.get("result") or "")
        if "taken back" in res or "refused" in res:
            continue
        if any(d.get("knob") == c["knob"] and d.get("dir") == "back" and d.get("from") == c["to"] for d in ch[n + 1:]):
            continue
        b, a = c["before"].get("fps"), c["after"].get("fps")
        if b is None or a is None:
            continue
        gains[c["knob"]] = gains.get(c["knob"], 0.0) + (a - b)
    total = sum(g for g in gains.values() if g > 0)
    big, small = [], []
    for kid, g in sorted(gains.items(), key=lambda x: -x[1]):
        line = f"{knobs[kid]['label']}: {g:+.1f} frames a second"
        (big if g >= BIG_GAIN_FPS and g >= BIG_GAIN_SHARE * total else small).append(line)
    return {"stamp": tour.get("stamp"), "phase": tour["phase"], "target": tour["target"],
            "start_fps": first.get("fps"), "start_low1": first.get("low1_fps"),
            "final_fps": last.get("fps"), "final_low1": last.get("low1_fps"),
            "changed": changed, "big": big, "small": small,
            "why": tour.get("stop_why") or next((c["note"] for c in reversed(ch) if c.get("note")), "")}


def _nums(s):
    if not s:
        return "not measured"
    return f"{s['fps']:g} a second, slowest 1% {s['low1_fps']:g}, {s['late_pct']:g}% late"


def story_lines(tour):
    """OPT-036 (Tefa 2026-12-12: "log the beginning fps and graphics settings and then after the run has ended, what
    it found and what made the improvements, if at all"): where it started, what each change did, before and after."""
    knobs = {k["id"]: k for k in tour["knobs"]}
    out = ["WHERE IT STARTED", "  Settings:"]
    for k in tour["knobs"]:
        s = tour["start"].get(k["id"])
        out.append(f"    {k['label']}: " + (_value(k, s) if s is not None else "not known"))
    out.append("  Each place at the first visit:")
    for sid, e in tour["spots"].items():
        f = (e.get("first") or {})
        if not f:
            continue
        gpu = (f.get("gpu") or {}).get("load_avg")
        out.append(f"    {e.get('label') or sid}: {_nums(f.get('summary'))}"
                   + (f", graphics card {gpu:g}% busy" if gpu is not None else ""))
    out += ["", "WHAT IT TRIED, AND WHAT HELPED"]
    changes = [c for c in tour.get("changes") or [] if c.get("knob") and c.get("dir") in ("raise", "lower")]
    allc = tour.get("changes") or []
    if not changes:
        why = [c["note"] for c in allc if c.get("note")]
        out.append("  No setting was changed" + (f": {why[-1]}" if why else "."))
    for c in changes:
        k = knobs.get(c["knob"], {"label": c["knob"], "steps": []})
        i = allc.index(c)
        back = next((d for d in allc[i + 1:] if d.get("knob") == c["knob"]), None)
        kept = not (back and back.get("dir") == "back")
        b, a = c.get("before") or {}, c.get("after") or {}
        what = (f"{_value(k, c['from'])} -> {_value(k, c['to'])}" if c.get("from") is not None and c.get("to") is not None
                else c["dir"])
        place = (tour["spots"].get(c.get("spot") or "", {}) or {}).get("label") or c.get("spot") or "the tuning spot"
        eff = ""
        if b.get("fps") and a.get("fps"):
            eff = (f": {b['fps']:g} -> {a['fps']:g} a second, slowest 1% {b.get('low1_fps', 0):g} -> "
                   f"{a.get('low1_fps', 0):g}, late {b.get('late_pct', 0):g}% -> {a.get('late_pct', 0):g}%")
        verdict = "KEPT" if kept else "put back" + (f" ({c['result']})" if "guard" in str(c.get("result")) or
                                                    "no help" in str(c.get("result")) else "")
        out.append(f"  {k['label']} {what} at {place}{eff}: {verdict}")
    out += ["", "BEFORE AND AFTER, EACH PLACE (first visit -> the last measure)"]
    better = 0
    rows = 0
    for sid, e in tour["spots"].items():
        f, l = (e.get("first") or {}).get("summary"), (e.get("last") or {}).get("summary")
        if not f or not l:
            continue
        rows += 1
        d = l["low1_fps"] - f["low1_fps"]
        word = "better" if d >= 1 or f["late_pct"] - l["late_pct"] >= 1 else ("worse" if d <= -1 else "about the same")
        better += word == "better"
        out.append(f"  {e.get('label') or sid}: {_nums(f)} -> {_nums(l)}: {word}")
    if rows:
        out.append(f"  In short: {better} of {rows} place(s) better than at the start.")
    out.append("")
    return out


def headset_lines(tour):
    """Which headset it was tuned for, and what the run really saw (OPT-037)."""
    from engine import headsets as H
    out = []
    pid, seen = tour.get("headset_profile"), tour.get("seen") or {}
    if pid:
        p = H.get(pid)
        out += ["", f"Tuned for: {p['label']} ({p['per_eye'][0]} x {p['per_eye'][1]} per eye, "
                    f"{'/'.join(map(str, p['rates']))} Hz; {p['connection']})"]
        if not tour.get("headset"):
            out.append("  the pretend headset was set to it for the run (its shape and full picture size), then put back")
        if p.get("public_specs_only"):
            out.append("  ! this profile is from the maker's public specs, not measured on the headset: " + p["public_note"])
    if seen.get("system") or seen.get("w"):
        out.append(f"  the run saw: {seen.get('system') or 'a headset with no name'}"
                   + (f", asking for {seen['w']} x {seen['h']} per eye" if seen.get("w") else "")
                   + (" (with Virtual Desktop this follows its streaming quality: Ultra asks for more)"
                      if tour.get("headset") else ""))
        other = H.match(seen.get("system"))
        if pid and other and other != pid:
            out.append(f"  ! the run saw a {H.get(other)['label']}, not the {H.get(pid)['label']} picked: these "
                       f"settings are for what was worn")
    return out


def methods_lines(tour):
    """OPT-034: every way the picture was made at the tuning spot, with its numbers, and the one kept."""
    from engine import methods as MT
    mv = tour.get("methods") or {}
    if not mv.get("results"):
        return []
    knobs = {k["id"]: k for k in tour["knobs"]}
    spot = (tour["spots"].get(tour.get("tuning_spot") or "", {}) or {}).get("label") or tour.get("tuning_spot")
    out = ["", f"THE WAYS THE PICTURE WAS MADE (each tried once at {spot})"]
    for kid, res in mv["results"].items():
        k = knobs.get(kid, {"label": kid})
        out.append(f"  {k['label']}:")
        for st, s in res.items():
            mark = "  <- KEPT (the fastest that passes the stepping guard)" if mv.get("chosen", {}).get(kid) == st else ""
            why = (mv.get("failed") or {}).get(kid, {}).get(st)
            out.append(f"    {MT.label(k, st)}: " + (_nums(s) + (f", uneven {s.get('uneven_pct', 0):g}%" if s else "")
                                                      if s else f"not measured ({why or 'too few frames'})") + mark)
        for st, why in (mv.get("skipped") or {}).get(kid, {}).items():
            out.append(f"    {MT.label(k, st)}: never tried: {why}")
    return out


def survey_lines(tour):
    """What each report-only setting (an HD pack, say) costs at the spots it was measured without; never a change."""
    res = (tour.get("survey") or {}).get("results") or {}
    if not res:
        return []
    knobs = {k["id"]: k for k in tour["knobs"]}
    out = ["", "What each of these costs (each was turned off for one test, then put back; nothing was removed: "
               "you decide):"]
    for kid, spots in res.items():
        k = knobs.get(kid, {"label": kid})
        out.append(f"  {k['label']}:")
        for sid, r in spots.items():
            label = r.get("label") or sid
            if r.get("not_measured"):
                out.append(f"    {label}: not measured ({r['not_measured']})")
                continue
            w, wo = r.get("with"), r.get("without")
            if not w or not wo or not w.get("fps") or not wo.get("fps"):
                out.append(f"    {label}: not measured (too few frames)")
                continue
            ms = round(1000.0 / w["fps"] - 1000.0 / wo["fps"], 2)
            if ms < C.SURVEY_KEEP_MS:
                word = "costs almost nothing here: keep it"
            elif ms < C.SURVEY_BIG_MS:
                word = "costs some here: keep it, or a smaller version if this spot is short of frames"
            else:
                word = "costs a lot here: a smaller version, or going without it, would help most"
            out.append(f"    {label}: {w['fps']:g} a second with it, {wo['fps']:g} without "
                       f"(slowest 1%: {w['low1_fps']:g} / {wo['low1_fps']:g}); about {max(ms, 0):g} ms a frame: {word}")
    return out


def undo(game):
    """Every file PCVR Performance Optimizer changed for this game put back as it was. Nothing is sent live while the game runs."""
    tour = T.load(game)
    lines = K.restore_all(game) or ["no file had been changed"]
    if C.game_running(tour["exe"]):
        lines.append("the game is running: nothing was sent to it live; restart the game so it starts from the "
                     "settings put back")
    else:
        for k in tour["knobs"]:
            if K.live_ok(k) and k["id"] in tour["start"]:
                K.push_live(k, k["steps"][tour["start"][k["id"]]], tour["exe"])
    tour["levels"] = dict(tour["start"])
    tour["phase"], tour["applied"] = "undone", {}
    T.save(game, tour)
    return lines


def summary_rows(rows, target):
    """One measure's numbers (used by the toolbox when it reports a look)."""
    return R.summarize(rows, target)
