"""botw_settings.py - set Breath of the Wild (Cemu + BetterVR) graphics in one go, with Cemu closed.

Why: BetterVR names its resolution steps in pixels for the headset it saw last ("4240x4624 (2x, ...)"). When the
headset's picture size changes (another headset, a pretend headset, a Virtual Desktop quality change), the saved name
no longer matches any step and Cemu silently falls back to 1x. This tool picks the step by its multiplier and reads the
pixel name from the rules.txt BetterVR generated at the last start, so the choice survives.

  python tools/botw_settings.py --res 1.75            # far view maxed + 1.75x
  python tools/botw_settings.py --res 2 --dry          # show what would change
  python tools/botw_settings.py --show                 # what the file holds now, and whether each name still matches

The Cemu settings file is backed up before every write (see BACKUP_DIR).
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

GAME = os.environ.get("BOTW_VR_DIR", r"C:\Games\Breath of the Wild VR")
SETTINGS = os.path.join(GAME, "portable", "settings_bettervr.xml")
GEN_RULES = os.path.join(GAME, "portable", "BetterVR", "BreathOfTheWild_Graphics", "rules.txt")
BACKUP_DIR = os.environ.get("BOTW_BACKUP_DIR", r"D:\claude video game stuff\backups\botw-settings")
PROGRAMS = ("cemu.exe", "bettervr_launcher.exe")

BVR_GFX = "BetterVR/BreathOfTheWild_Graphics/rules.txt"
FPSPP = "../BetterVR/packs/graphicPacks/BreathOfTheWild/Mods/FPS++/rules.txt"
DRAW = "../BetterVR/packs/graphicPacks/BreathOfTheWild/Mods/DrawDistance/rules.txt"
FARVIEW = "../BetterVR/packs/graphicPacks/BreathOfTheWild/Mods/VRFarView/rules.txt"   # our copy of DrawDistance, longer steps
AF = "../BetterVR/packs/graphicPacks/BreathOfTheWild/Mods/VRTextureFiltering/rules.txt"
MEM = "../BetterVR/packs/graphicPacks/BreathOfTheWild/Mods/ExtendedMemory/rules.txt"

# Far view first (Tefa 2026-12-14: "prioritize draw distance and seeing things as far as possible, then resolution").
FAR_VIEW = {
    FARVIEW: {
        "NPC, Enemies And Other Entities": "Extreme (2x)",
        "Terrain, Buildings, Landmarks And Other Objects": "Beyond (1.75, about 2x as far)",
        "Trees (3D Before Flat Cards)": "Beyond",
        "Grass Distance": "Beyond (0.3)",
        "Texture Distance Detail": "Slightly higher (-1)",
    },
    AF: {"Anisotropic Filtering": "16x (Sharpest)"},
    BVR_GFX: {
        "Shadow Draw Distance": "Very High (Recommended)",   # Ultra spread the shadow map thin: flicker (Tefa 2026-12-14)
        "Shadows": "Ultra (300%)",
    },
    FPSPP: {},
    MEM: {},
}
OFF = [DRAW]          # VR Far View replaces it: both patch the same places
FPS_NAMES = {72: ("72FPS Limit", "72FPS (ideal for 144Hz displays)"),
             90: ("90FPS Limit", "90FPS (ideal for 360/180/90Hz displays)")}


def running():
    out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True).stdout.lower()
    return [p for p in PROGRAMS if f'"{p}"' in out]


def res_name(mult):
    """The pixel name BetterVR gave the step `mult` for the headset it saw last (the plain, non-wide list)."""
    tag = f"({mult:g}x,"
    with open(GEN_RULES, encoding="utf-8", errors="replace") as f:
        for name in re.findall(r"^name = (.+)$", f.read(), re.M):
            if tag in name:
                return name.strip()          # the first match is the plain list; the wide list comes after it
    raise SystemExit(f"no {mult:g}x step in {GEN_RULES}; BetterVR offers 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.25, 3")


def entry(root, filename):
    gp = root.find("GraphicPack")
    for e in gp.findall("Entry"):
        if e.get("filename") == filename:
            return e
    e = ET.SubElement(gp, "Entry", {"filename": filename})
    return e


def set_preset(e, category, preset):
    for p in e.findall("Preset"):
        if p.findtext("category") == category:
            old = p.findtext("preset")
            p.find("preset").text = preset
            return old
    p = ET.SubElement(e, "Preset")
    ET.SubElement(p, "category").text = category
    ET.SubElement(p, "preset").text = preset
    return None


def show():
    root = ET.parse(SETTINGS).getroot()
    names = set(re.findall(r"^name = (.+)$", open(GEN_RULES, encoding="utf-8", errors="replace").read(), re.M))
    for e in root.find("GraphicPack").findall("Entry"):
        print(e.get("filename"))
        for p in e.findall("Preset"):
            val = p.findtext("preset")
            flag = ""
            if e.get("filename") == BVR_GFX and val not in {n.strip() for n in names}:
                flag = "   <-- NO SUCH STEP NOW: Cemu falls back to the default"
            print(f"   {p.findtext('category')}: {val}{flag}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", type=float, help="resolution multiplier: 0.75 1 1.25 1.5 1.75 2 2.25 3")
    ap.add_argument("--fps", type=int, default=72, choices=sorted(FPS_NAMES),
                    help="the game's frame cap; match Virtual Desktop's rate (Tefa 2026-12-14: 72)")
    ap.add_argument("--set", action="append", default=[], metavar="CATEGORY=PRESET",
                    help="one more choice in VR Far View, e.g. \"Grass Distance=Max (0.2, test)\"")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--dead-ok", action="store_true",
                    help="the launcher is listed but dead (taskkill: 'no running instance'; seen 2026-12-14 after a quit)")
    a = ap.parse_args()
    if a.show:
        show()
        return 0
    if a.res is None:
        ap.error("--res is needed")
    if not a.dry and not a.dead_ok and running():
        print(f"close the game first ({', '.join(running())} is running): Cemu writes this file when it quits")
        return 1
    want = {k: dict(v) for k, v in FAR_VIEW.items()}
    want[BVR_GFX]["VR Resolution Multiplier"] = res_name(a.res)
    lim, rate = FPS_NAMES[a.fps]
    want[FPSPP] = {"FPS Limit": lim, "Framerate Limit": rate}
    for kv in a.set:
        k, v = kv.split("=", 1)
        want[FARVIEW][k.strip()] = v.strip()
    tree = ET.parse(SETTINGS)
    root = tree.getroot()
    changes = []
    for fn, presets in want.items():
        e = entry(root, fn)
        for cat, val in presets.items():
            old = set_preset(e, cat, val)
            if old != val:
                changes.append(f"{fn.split('/')[-2]}: {cat}: {old} -> {val}")
    gp = root.find("GraphicPack")
    for fn in OFF:
        for e in gp.findall("Entry"):
            if e.get("filename") == fn:
                gp.remove(e)
                changes.append(f"{fn.split('/')[-2]}: switched off")
    print("\n".join(changes) or "nothing to change")
    if a.dry or not changes:
        return 0
    os.makedirs(BACKUP_DIR, exist_ok=True)
    bk = os.path.join(BACKUP_DIR, time.strftime("settings_bettervr-%Y-%m-%d_%H-%M-%S.xml"))
    shutil.copy2(SETTINGS, bk)
    ET.indent(tree, space="    ")
    tree.write(SETTINGS, encoding="utf-8", xml_declaration=True)
    print(f"saved; the old file is kept as {bk}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
