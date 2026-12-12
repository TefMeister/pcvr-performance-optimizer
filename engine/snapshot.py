"""snapshot.py - pictures at a tour's key points (OPT-050, Tefa 2026-12-12: "take snapshots of important key points"),
from the pretend headset (the OpenXR Simulator's own picture of the left eye, asked for through its request file).

Taken by the toolbox itself, for an AI run and a standalone run alike: in play at each spot (spot_arrived), before each
measure (look_and_measure) and at any to_play step a pack marks {"do": "snapshot", "label": ...}. Each is saved half
size as a PNG in <OPTIMIZER_DIR>/<game>/snapshots/<tour stamp>/NN_<label>.png (standard library only: the simulator's
BMP is read and written as PNG here) and goes into the tour card. With the real headset there is no simulator picture:
nothing is taken, and the tour says so once.
"""
import json
import os
import re
import struct
import time
import uuid
import zlib

from engine import settings as C

WAIT_S = float(os.environ.get("OPTIMIZER_SNAPSHOT_WAIT_S") or 8.0)                # a picture comes within a frame or two; a simulator that is not running never answers
SCALE = 2                    # saved at half size (a Quest 3 eye picture is 2064 x 2208)


def _dir():
    return C.sim_data_dir()


def request(timeout=WAIT_S):
    """The simulator's picture as (width, height, rows of RGB bytes) or None when it did not answer."""
    cid = uuid.uuid4().hex
    req = os.path.join(_dir(), "screenshot_request.json")
    os.makedirs(_dir(), exist_ok=True)
    tmp = req + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"eye": "left", "layer": "projection", "capture_id": cid}, f)
    os.replace(tmp, req)
    bmp = os.path.join(_dir(), f"screenshot.{cid}.bmp")
    t0 = time.time()
    while time.time() - t0 < timeout:
        if os.path.isfile(bmp):
            time.sleep(0.3)                      # let it be written whole
            try:
                out = read_bmp(bmp)
            finally:
                for p in (bmp, os.path.join(_dir(), f"screenshot_status.{cid}.json")):
                    try:
                        os.remove(p)
                    except OSError:
                        pass
            return out
        time.sleep(0.2)
    return None


def read_bmp(path):
    """An uncompressed 24- or 32-bit BMP as (w, h, [row bytes RGB, top row first])."""
    with open(path, "rb") as f:
        d = f.read()
    off = struct.unpack_from("<I", d, 10)[0]
    w, h = struct.unpack_from("<ii", d, 18)
    bpp = struct.unpack_from("<H", d, 28)[0]
    if bpp not in (24, 32):
        raise ValueError(f"a {bpp}-bit picture is not read here")
    step = bpp // 8
    stride = (w * step + 3) & ~3
    rows = []
    for y in range(abs(h)):
        src = y if h < 0 else abs(h) - 1 - y
        r = d[off + src * stride: off + src * stride + w * step]
        rgb = bytearray(w * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = r[2::step], r[1::step], r[0::step]
        rows.append(bytes(rgb))
    return w, abs(h), rows


def write_png(path, w, h, rows, scale=SCALE):
    """Rows of RGB as a PNG, every `scale`-th pixel kept (a plain, fast shrink)."""
    if scale > 1:
        keep = [i * 3 for i in range(0, w, scale)]
        rows = [b"".join(row[i:i + 3] for i in keep) for row in rows[::scale]]
        w, h = len(rows[0]) // 3, len(rows)
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return w, h


def take(game, stamp, label, headset=False):
    """Save one snapshot; (path or None, a plain line)."""
    if headset:
        return None, "no snapshot: with the real headset there is no pretend-headset picture"
    pic = request()
    if not pic:
        return None, "no snapshot: the pretend headset did not answer"
    d = os.path.join(C.game_dir(game), "snapshots", stamp or "tour")
    os.makedirs(d, exist_ok=True)
    n = len([x for x in os.listdir(d) if x.endswith(".png")]) + 1
    name = f"{n:02d}_{re.sub(r'[^A-Za-z0-9]+', '-', label).strip('-')[:60] or 'snapshot'}.png"
    w, h = write_png(os.path.join(d, name), *pic)
    return os.path.join(d, name), f"snapshot {name} ({w} x {h})"
