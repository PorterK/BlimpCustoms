#!/usr/bin/env python3
"""
BlimpCustoms - hero model generator (christmas_tree, holiday_wreath, string_lights).

Pure Python 3 stdlib (zlib/struct/json/math/random). Produces, for each model id:
  resourcepack/assets/blimpcustoms/items/<id>.json         (26.x item definition)
  resourcepack/assets/blimpcustoms/models/item/<id>.json   (Blockbench-style element model)
  resourcepack/assets/blimpcustoms/textures/item/<id>.png  (64x64 hand-shaded pixel-art atlas)

Every texture is an atlas of named material regions painted procedurally with a fixed seed.
Every cube face is UV-mapped into one of those regions, either:
  * "tile" - texel density of PPU pixels per model unit, random integer offset inside the region
            (organic variation for needles / wood grain / cord), or
  * "fit"  - the whole region (or a fractional sub-rect) stretched over the face
            (baubles, bulbs, star, carved panels, quilted skirt with gold border).

Run:  python3 tools/gen_models_opus.py
"""

import json
import math
import os
import random
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NS_DIR = os.path.join(ROOT, "resourcepack", "assets", "blimpcustoms")
NAMESPACE = "blimpcustoms"
TEX = 64  # atlas size in pixels
VALID_ANGLES = (-45.0, -22.5, 0.0, 22.5, 45.0)
FACES = ("north", "south", "east", "west", "up", "down")
SEED = 0xC0FFEE + 2026

# --------------------------------------------------------------------------------------
# Colour helpers
# --------------------------------------------------------------------------------------


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else v


def rgba(c, a=255):
    return (int(clamp(round(c[0]))), int(clamp(round(c[1]))), int(clamp(round(c[2]))), a)


def mix(a, b, t):
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def shade(c, f):
    return (c[0] * f, c[1] * f, c[2] * f)


def hexc(h):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# --------------------------------------------------------------------------------------
# Canvas + PNG writer
# --------------------------------------------------------------------------------------


class Canvas:
    def __init__(self, w=TEX, h=TEX):
        self.w, self.h = w, h
        self.px = [[(0, 0, 0, 0) for _ in range(w)] for _ in range(h)]

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = c if len(c) == 4 else rgba(c)

    def get(self, x, y):
        return self.px[y][x]

    def png_bytes(self):
        raw = bytearray()
        for row in self.px:
            raw.append(0)  # filter: none
            for p in row:
                raw.extend(p)

        def chunk(tag, data):
            body = tag + data
            return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 6, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def decode_png_rgba(data):
    """Minimal decoder for our own (filter-0, RGBA8) PNGs - used for validation."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "bad PNG signature"
    pos, idat = 8, b""
    w = h = 0
    while pos < len(data):
        (ln,) = struct.unpack(">I", data[pos:pos + 4])
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        crc = struct.unpack(">I", data[pos + 8 + ln:pos + 12 + ln])[0]
        assert zlib.crc32(tag + body) & 0xFFFFFFFF == crc, "bad CRC in %r" % tag
        if tag == b"IHDR":
            w, h, depth, ctype = struct.unpack(">IIBB", body[:10])
            assert depth == 8 and ctype == 6, "expected RGBA8"
        elif tag == b"IDAT":
            idat += body
        pos += 12 + ln
    raw = zlib.decompress(idat)
    assert len(raw) == h * (w * 4 + 1), "IDAT size mismatch"
    rows = []
    for y in range(h):
        off = y * (w * 4 + 1)
        assert raw[off] == 0
        line = raw[off + 1:off + 1 + w * 4]
        rows.append([tuple(line[i:i + 4]) for i in range(0, w * 4, 4)])
    return w, h, rows


# --------------------------------------------------------------------------------------
# Material painters  (each paints region R = (x, y, w, h) of the canvas)
# --------------------------------------------------------------------------------------


def each(R):
    x0, y0, w, h = R
    for y in range(h):
        for x in range(w):
            yield x, y, x0 + x, y0 + y


def p_pine(cv, R, rng, base, light, dark, hi, deep):
    x0, y0, w, h = R
    grid = [[None] * w for _ in range(h)]
    for x, y, _, _ in each(R):
        g = 1.07 - 0.16 * (y / max(1, h - 1)) + rng.uniform(-0.06, 0.06)
        grid[y][x] = shade(base, g)
    # Needle strokes: short downward-slanting diagonals, wrapping for seamless tiling.
    for _ in range(int(w * h * 0.42)):
        sx, sy = rng.randrange(w), rng.randrange(h)
        d = rng.choice((-1, 1))
        col = rng.choice((light, light, light, dark, dark, mix(base, light, 0.5)))
        for k in range(rng.randint(2, 4)):
            xx, yy = (sx + d * k) % w, (sy + k) % h
            grid[yy][xx] = shade(col, 1.05 - 0.14 * (yy / max(1, h - 1)))
    for _ in range(int(w * h * 0.06)):
        grid[rng.randrange(h)][rng.randrange(w)] = deep
    for _ in range(int(w * h * 0.07)):
        grid[rng.randrange(h)][rng.randrange(w)] = hi
    for x, y, X, Y in each(R):
        cv.set(X, Y, grid[y][x])


def p_snow(cv, R, rng):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        t = y / max(1, h - 1)
        c = mix(hexc("F4F9FF"), hexc("C9D9EE"), t * 0.8 + rng.uniform(-0.12, 0.12))
        if rng.random() < 0.06:
            c = hexc("FFFFFF")
        if rng.random() < 0.05:
            c = hexc("AFC4E2")
        cv.set(X, Y, c)


def p_oak_panel(cv, R, rng):
    """Warm oak with flowing grain, a bevelled carved frame and a carved diamond motif."""
    x0, y0, w, h = R
    base, dark, light = hexc("A86E3A"), hexc("7A4B24"), hexc("C98E54")
    ph = rng.uniform(0, 6.28)
    for x, y, X, Y in each(R):
        g = math.sin((y + 1.4 * math.sin(x * 0.55 + ph)) * 1.55)
        c = mix(base, dark, 0.28 + 0.28 * g) if g > 0.2 else mix(base, light, 0.25 * (0.2 - g))
        c = shade(c, 1.0 + rng.uniform(-0.05, 0.05))
        # recessed inner panel
        if 3 <= x <= w - 4 and 3 <= y <= h - 4:
            c = shade(c, 0.86)
            if x == 3 or y == 3:
                c = shade(c, 0.72)  # recess shadow (top/left)
            elif x == w - 4 or y == h - 4:
                c = mix(c, light, 0.55)  # recess catch-light (bottom/right)
            md = abs(x - (w - 1) / 2.0) + abs(y - (h - 1) / 2.0)
            if 2.0 <= md <= 3.0:
                c = shade(c, 0.7)  # carved diamond groove
            elif md < 1.1:
                c = hexc("D9A35F")  # inlaid gold-ish boss
        # bevelled outer frame
        if x == 0 or y == 0 or x == w - 1 or y == h - 1:
            c = hexc("5A3518")
        elif x == 1 or y == 1:
            c = mix(c, hexc("E0AA6C"), 0.6)
        elif x == w - 2 or y == h - 2:
            c = shade(c, 0.72)
        cv.set(X, Y, c)


def p_wood_vertical(cv, R, rng, base, dark, light):
    x0, y0, w, h = R
    ph = rng.uniform(0, 6.28)
    for x, y, X, Y in each(R):
        g = math.sin((x + 0.9 * math.sin(y * 0.6 + ph)) * 2.1)
        c = mix(base, dark, 0.35 + 0.3 * g) if g > 0 else mix(base, light, -0.35 * g)
        if rng.random() < 0.04:
            c = shade(c, 0.75)
        cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.05, 0.05)))


def p_end_rings(cv, R, rng):
    x0, y0, w, h = R
    cx, cy = (w - 1) / 2.0 + 0.3, (h - 1) / 2.0 - 0.2
    for x, y, X, Y in each(R):
        d = math.hypot(x - cx, y - cy)
        ring = math.sin(d * 2.6)
        c = mix(hexc("C79158"), hexc("8E5A2C"), 0.5 + 0.45 * ring)
        if x in (0, w - 1) or y in (0, h - 1):
            c = hexc("6B4020")
        cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.05, 0.05)))


def p_bark(cv, R, rng):
    x0, y0, w, h = R
    cols = [rng.uniform(0, 6.28) for _ in range(w)]
    for x, y, X, Y in each(R):
        fiss = math.sin(x * 1.9 + math.sin(y * 0.7 + cols[x] * 0.3) * 1.2)
        c = mix(hexc("5E3B22"), hexc("8A5E3A"), 0.5 + 0.5 * fiss)
        if fiss < -0.75:
            c = hexc("3A2414")
        cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.07, 0.07)))


def p_iron(cv, R, rng, rivets=True):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        t = y / max(1, h - 1)
        c = mix(hexc("5A5D66"), hexc("2E3036"), t)
        c = shade(c, 1.0 + rng.uniform(-0.06, 0.06) + (0.08 if y == 0 else 0))
        if rivets and y == h // 2 and x % 4 == 1:
            c = hexc("A9ADB8")
        elif rivets and y == h // 2 + 1 and x % 4 == 1:
            c = hexc("1E1F23")
        cv.set(X, Y, c)


def p_gold(cv, R, rng, base=hexc("D9A53A"), hi=hexc("FFE58A"), lo=hexc("8F5E14")):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        t = y / max(1, h - 1)
        band = math.exp(-((t - 0.28) / 0.16) ** 2)
        c = mix(mix(base, lo, t * 0.8), hi, band * 0.75)
        c = shade(c, 1.0 + rng.uniform(-0.05, 0.05))
        if rng.random() < 0.05:
            c = hexc("FFF6C8")
        cv.set(X, Y, c)


def p_tinsel(cv, R, rng):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        s = (x + 2 * y) % 5
        c = [hexc("FFE07A"), hexc("E8B23A"), hexc("B07A18"), hexc("F2C64C"), hexc("D49A2A")][s]
        if rng.random() < 0.08:
            c = hexc("FFFFFF")
        elif rng.random() < 0.06:
            c = hexc("C0392B")  # occasional red foil glint
        cv.set(X, Y, c)


def p_soil(cv, R, rng):
    for x, y, X, Y in each(R):
        c = mix(hexc("4A3020"), hexc("2C1C12"), rng.random())
        if rng.random() < 0.08:
            c = hexc("7A5A3E")  # pebble
        if rng.random() < 0.05:
            c = hexc("3E5A2C")  # moss fleck
        cv.set(X, Y, c)


def p_skirt(cv, R, rng):
    """Red velvet quilted tree skirt with stitched diamonds and a double gold border."""
    x0, y0, w, h = R
    base, dark, puff = hexc("A3121E"), hexc("6E0A14"), hexc("D23A44")
    for x, y, X, Y in each(R):
        a, b = (x + y + 1) % 8, (x - y + 9) % 8
        pa, pb = min(a, 8 - a) / 4.0, min(b, 8 - b) / 4.0
        p = min(pa, pb)
        c = mix(shade(base, 0.85), puff, p * 0.7)  # puffy quilted diamonds
        if a == 0 or b == 0:
            c = dark
            if (x + 2 * y) % 8 == 0:
                c = hexc("E8C06A")  # sparse gold stitch knots
        c = shade(c, 1.0 + rng.uniform(-0.05, 0.05))
        e = min(x, y, w - 1 - x, h - 1 - y)
        if e == 0:
            c = hexc("F5C842") if (x + y) % 3 else hexc("FFF0A8")  # gold braid edge
        cv.set(X, Y, c)


def p_sphere(cv, R, rng, base, spec=hexc("FFFFFF"), metallic=False):
    x0, y0, w, h = R
    L = (-0.5, -0.6, 0.62)
    ln = math.sqrt(sum(v * v for v in L))
    L = tuple(v / ln for v in L)
    for x, y, X, Y in each(R):
        cx = (x + 0.5) / w * 2 - 1
        cy = (y + 0.5) / h * 2 - 1
        d2 = cx * cx + cy * cy
        if d2 <= 1.0:
            nz = math.sqrt(1 - d2)
            lam = max(0.0, cx * L[0] + cy * L[1] + nz * L[2])
            c = shade(base, 0.38 + 0.8 * lam)
            if metallic:
                c = mix(c, hexc("FFFFFF"), 0.25 * max(0.0, math.sin(cy * 5.0)))
            sp = lam ** 18
            c = mix(c, spec, min(1.0, sp * 1.4))
            if 0.82 < d2:
                c = mix(c, shade(base, 0.45), 0.5)  # rim
        else:
            c = shade(base, 0.32)
        cv.set(X, Y, c)


def p_glow(cv, R, rng, center, edge):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        cx = (x + 0.5) / w * 2 - 1
        cy = (y + 0.5) / h * 2 - 1
        d = min(1.0, math.hypot(cx, cy) / 1.25)
        cv.set(X, Y, mix(center, edge, d * d))


def p_star(cv, R, rng):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        cx = (x + 0.5) / w * 2 - 1
        cy = (y + 0.5) / h * 2 - 1
        d = math.hypot(cx, cy)
        c = mix(hexc("FFF7C2"), hexc("F5B21E"), min(1.0, d))
        if abs(cx) < 0.18 or abs(cy) < 0.18:
            c = mix(c, hexc("FFFFFF"), 0.45)  # cross sparkle
        if x in (0, w - 1) or y in (0, h - 1):
            c = hexc("D98A0E")
        cv.set(X, Y, c)


def p_velvet(cv, R, rng, base, sheen, dark, fold_step=5):
    """Red velvet with a diagonal satin sheen band and soft fold creases."""
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        t = (x + y) / float(w + h - 2)
        band = math.exp(-((t - 0.36) / 0.11) ** 2) + 0.45 * math.exp(-((t - 0.74) / 0.07) ** 2)
        c = mix(base, sheen, 0.55 * band)
        if (x - y) % fold_step == 0:
            c = mix(c, dark, 0.45)  # fold crease
        elif (x - y) % fold_step == 1:
            c = mix(c, sheen, 0.12)
        c = shade(c, 1.0 + rng.uniform(-0.05, 0.05))
        cv.set(X, Y, c)


def p_velvet_tail(cv, R, rng):
    x0, y0, w, h = R
    p_velvet(cv, R, rng, hexc("A8121F"), hexc("F06A74"), hexc("5C0610"))
    for x, y, X, Y in each(R):
        if x == 0 or x == w - 1:
            cv.set(X, Y, hexc("F2C04A") if y % 3 else hexc("FFF0A6"))
        elif x == 1 or x == w - 2:
            cv.set(X, Y, hexc("9C6A12"))
        # notched swallow-tail end (dark V) in the last rows
        if y >= h - 3 and abs(x - (w - 1) / 2.0) <= (y - (h - 3)) + 0.5:
            cv.set(X, Y, hexc("3A040A"))


def p_holly(cv, R, rng):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        cx = (x + 0.5) / w * 2 - 1
        cy = (y + 0.5) / h * 2 - 1
        c = mix(hexc("2F8A45"), hexc("144A26"), (cy + 1) / 2 * 0.8 + rng.uniform(-0.08, 0.08))
        if abs(cy) < 0.2:
            c = hexc("7CC487")  # midrib
        elif abs(cy - cx * 0.6) < 0.12 or abs(cy + cx * 0.6) < 0.12:
            c = mix(c, hexc("5FAE6C"), 0.5)  # side veins
        if x in (0, w - 1) or y in (0, h - 1):
            c = hexc("0E3A1C") if (x + y) % 2 else hexc("3E9C54")  # spiky toothed edge
        if (x, y) in ((2, 1), (3, 1), (2, 2)):
            c = hexc("BFF0C4")  # gloss
        cv.set(X, Y, c)


def p_pinecone(cv, R, rng):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        row = y // 2
        xx = (x + (row % 2) * 2) % 4
        c = hexc("7A4A26")
        if y % 2 == 0:
            c = hexc("B07844") if xx in (1, 2) else hexc("5A3218")  # scale tip / gap
        else:
            c = hexc("8C5830") if xx in (1, 2) else hexc("3C2010")
        if xx == 1 and y % 2 == 0 and rng.random() < 0.5:
            c = hexc("D6A06A")
        cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.05, 0.05)))


def p_bell(cv, R, rng):
    x0, y0, w, h = R
    p_sphere(cv, R, rng, hexc("E8B436"), hexc("FFFBE0"), metallic=True)
    for x in range(1, w - 1):
        cv.set(x0 + x, y0 + h - 3, hexc("5A3A08"))  # jingle slot
    cv.set(x0 + w // 2, y0 + h - 2, hexc("2A1A04"))
    cv.set(x0 + w // 2 - 1, y0 + h - 2, hexc("2A1A04"))


def p_cord(cv, R, rng, base, light, dark):
    for x, y, X, Y in each(R):
        s = (x + y * 2) % 4
        c = light if s == 0 else base if s in (1, 3) else dark
        if y == 0:
            c = mix(c, hexc("8FA894"), 0.25)
        cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.05, 0.05)))


def p_brass(cv, R, rng):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        c = hexc("E3B95A") if y % 2 == 0 else hexc("8E6522")  # screw threads
        c = mix(c, hexc("FFF0B8"), 0.35 if x == 1 else 0.0)
        c = shade(c, 0.85 if x == w - 1 else 1.0)
        cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.04, 0.04)))


def p_socket(cv, R, rng):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        c = mix(hexc("2C6E3E"), hexc("10301A"), y / max(1, h - 1))
        if x == 1:
            c = mix(c, hexc("8FD3A0"), 0.45)  # plastic gloss streak
        if y == h - 1:
            c = hexc("0A1E10")
        cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.04, 0.04)))


def p_bulb(cv, R, rng, color, core):
    """Vintage C9 glass: vertical glow profile, faceted ribs, specular streak."""
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        cx = (x + 0.5) / w * 2 - 1
        ty = (y + 0.5) / h
        glow = math.exp(-((ty - 0.48) / 0.3) ** 2) * (1 - 0.55 * cx * cx)
        c = mix(shade(color, 0.78), core, 0.55 * glow)
        if x in (2, 5):
            c = shade(c, 0.9)  # facet ribs
        if x == 1 and 0.18 < ty < 0.78:
            c = mix(c, hexc("FFFFFF"), 0.6)  # specular streak
        if x == 2 and 0.25 < ty < 0.45:
            c = mix(c, hexc("FFFFFF"), 0.35)
        cv.set(X, Y, c)


def p_filler(cv, rng):
    for y in range(cv.h):
        for x in range(cv.w):
            if cv.px[y][x][3] == 0:
                cv.set(x, y, mix(hexc("16301E"), hexc("1E3E28"), rng.random()))


PINE = dict(base=hexc("2C6B3A"), light=hexc("4E9A52"), dark=hexc("1B4A28"), hi=hexc("8CCB7A"), deep=hexc("0E2A17"))
PINE_DARK = dict(base=hexc("1F5A3A"), light=hexc("3C8458"), dark=hexc("123D26"), hi=hexc("6FB48A"), deep=hexc("082016"))
PINE_LIGHT = dict(base=hexc("3E8446"), light=hexc("6DB863"), dark=hexc("27602F"), hi=hexc("B2E28E"), deep=hexc("163C1E"))


# --------------------------------------------------------------------------------------
# Model builder
# --------------------------------------------------------------------------------------


class Model:
    def __init__(self, mid, atlas, ppu, seed):
        self.id = mid
        self.atlas = atlas  # name -> (x, y, w, h, painter)
        self.ppu = ppu
        self.rng = random.Random(seed)
        self.elements = []

    def cube(self, name, frm, to, mat, mode="tile", frac=None, rot=None, emit=0, shade_on=True, faces=None):
        frm = [round(v, 4) for v in frm]
        to = [round(v, 4) for v in to]
        el = {"name": name, "from": frm, "to": to}
        if rot is not None:
            axis, angle, origin = rot
            el["rotation"] = {"angle": angle, "axis": axis, "origin": [round(v, 4) for v in origin]}
        if not shade_on:
            el["shade"] = False
        if emit:
            el["light_emission"] = int(emit)
        dx, dy, dz = to[0] - frm[0], to[1] - frm[1], to[2] - frm[2]
        dims = {"north": (dx, dy), "south": (dx, dy), "east": (dz, dy), "west": (dz, dy),
                "up": (dx, dz), "down": (dx, dz)}
        fj = {}
        for f in FACES:
            m, md, fr = mat, mode, frac
            if faces and f in faces:
                spec = faces[f]
                m = spec[0]
                md = spec[1] if len(spec) > 1 else "tile"
                fr = spec[2] if len(spec) > 2 else None
            fj[f] = {"uv": self.uv(m, md, fr, dims[f]), "texture": "#tex"}
        el["faces"] = fj
        self.elements.append(el)
        return el

    def uv(self, mat, mode, frac, dims):
        rx, ry, rw, rh = self.atlas[mat][:4]
        if mode == "fit":
            fx0, fy0, fx1, fy1 = frac or (0.0, 0.0, 1.0, 1.0)
            u0, v0, u1, v1 = rx + rw * fx0, ry + rh * fy0, rx + rw * fx1, ry + rh * fy1
        else:
            pw = min(dims[0] * self.ppu, rw)
            ph = min(dims[1] * self.ppu, rh)
            ox = self.rng.randint(0, int(math.floor(rw - pw)))
            oy = self.rng.randint(0, int(math.floor(rh - ph)))
            u0, v0, u1, v1 = rx + ox, ry + oy, rx + ox + pw, ry + oy + ph
        s = 16.0 / TEX
        return [round(u0 * s, 4), round(v0 * s, 4), round(u1 * s, 4), round(v1 * s, 4)]

    def paint(self):
        cv = Canvas()
        rng = random.Random(SEED + sum(ord(ch) for ch in self.id) * 7919)
        for name in sorted(self.atlas, key=lambda n: (self.atlas[n][1], self.atlas[n][0])):
            x, y, w, h, painter = self.atlas[name]
            painter(cv, (x, y, w, h), rng)
        p_filler(cv, rng)
        return cv


def box_c(cx, cy, cz, sx, sy, sz):
    """from/to of an axis-aligned box from its center and size."""
    return ([cx - sx / 2.0, cy - sy / 2.0, cz - sz / 2.0], [cx + sx / 2.0, cy + sy / 2.0, cz + sz / 2.0])


def line_box(cx, cy, z0, z1, length, thick, line_angle):
    """A box in the XY plane whose long axis follows `line_angle` (multiple of 22.5 deg).
    Returns (from, to, rotation) using a long-X or long-Y box and an allowed Z rotation."""
    a = ((line_angle + 90.0) % 180.0) - 90.0  # (-90, 90]
    if a == -90.0:
        a = 90.0
    if a in VALID_ANGLES:
        sx, sy, rot = length, thick, a
    else:
        r = a - 90.0 if a > 0 else a + 90.0
        sx, sy, rot = thick, length, r
    assert rot in VALID_ANGLES, (line_angle, rot)
    frm = [cx - sx / 2.0, cy - sy / 2.0, z0]
    to = [cx + sx / 2.0, cy + sy / 2.0, z1]
    rotation = None if rot == 0.0 else ("z", rot, [cx, cy, (z0 + z1) / 2.0])
    return frm, to, rotation


# --------------------------------------------------------------------------------------
# 1. CHRISTMAS TREE
# --------------------------------------------------------------------------------------


def build_tree():
    atlas = {
        "pine": (0, 0, 16, 16, lambda c, R, r: p_pine(c, R, r, **PINE)),
        "pine_dark": (16, 0, 16, 16, lambda c, R, r: p_pine(c, R, r, **PINE_DARK)),
        "pine_light": (32, 0, 16, 16, lambda c, R, r: p_pine(c, R, r, **PINE_LIGHT)),
        "skirt": (48, 0, 16, 16, p_skirt),
        "oak_panel": (0, 16, 16, 16, p_oak_panel),
        "oak_dark": (16, 16, 8, 16, lambda c, R, r: p_wood_vertical(c, R, r, hexc("85542C"), hexc("5A3418"), hexc("B07A44"))),
        "bark": (24, 16, 8, 16, p_bark),
        "iron": (32, 16, 16, 8, p_iron),
        "gold": (32, 24, 16, 8, p_gold),
        "tinsel": (48, 16, 16, 8, p_tinsel),
        "soil": (48, 24, 8, 8, p_soil),
        "oak_end": (56, 24, 8, 8, p_end_rings),
        "bauble_red": (0, 32, 8, 8, lambda c, R, r: p_sphere(c, R, r, hexc("D01A2E"))),
        "bauble_gold": (8, 32, 8, 8, lambda c, R, r: p_sphere(c, R, r, hexc("F0B428"), hexc("FFFBE0"), metallic=True)),
        "bauble_cyan": (16, 32, 8, 8, lambda c, R, r: p_sphere(c, R, r, hexc("3FC6EC"), hexc("F2FEFF"))),
        "bauble_silver": (24, 32, 8, 8, lambda c, R, r: p_sphere(c, R, r, hexc("C4CAD6"), hexc("FFFFFF"), metallic=True)),
        "star": (32, 32, 8, 8, p_star),
        "star_core": (40, 32, 8, 8, lambda c, R, r: p_glow(c, R, r, hexc("FFFFFF"), hexc("FFE680"))),
        "light_warm": (48, 32, 4, 4, lambda c, R, r: p_glow(c, R, r, hexc("FFFDF0"), hexc("FFD98C"))),
        "light_amber": (52, 32, 4, 4, lambda c, R, r: p_glow(c, R, r, hexc("FFF0B0"), hexc("FF9F2E"))),
        "snow": (0, 40, 16, 8, p_snow),
    }
    m = Model("christmas_tree", atlas, ppu=1.0, seed=SEED + 1)
    C = 8.0

    # --- Floor tree skirt (quilted red velvet, gold + fur border via fit-mapped region) ---
    m.cube("skirt_outer", [0.5, 0, 0.5], [15.5, 0.5, 15.5], "skirt", "fit")
    m.cube("skirt_outer_45", [1.0, 0, 1.0], [15.0, 0.65, 15.0], "skirt", "fit", rot=("y", 45.0, [C, 0, C]))
    m.cube("skirt_flare", [2.0, 0.5, 2.0], [14.0, 1.15, 14.0], "skirt", "fit")
    m.cube("skirt_flare_45", [2.75, 0.5, 2.75], [13.25, 1.3, 13.25], "skirt", "fit", rot=("y", 45.0, [C, 0.9, C]))

    # --- Carved oak planter ---
    m.cube("pot_plinth", [3.0, 0.2, 3.0], [13.0, 1.4, 13.0], "iron")
    m.cube("pot_body", [3.5, 1.2, 3.5], [12.5, 6.0, 12.5], "oak_panel", "fit", faces={"up": ("soil",), "down": ("oak_dark",)})
    for i, (px, pz) in enumerate(((3.1, 3.1), (11.4, 3.1), (3.1, 11.4), (11.4, 11.4))):
        m.cube("pot_post_%d" % i, [px, 1.0, pz], [px + 1.5, 6.35, pz + 1.5], "oak_dark",
               faces={"up": ("oak_end", "fit")})
    m.cube("pot_iron_band", [3.3, 1.9, 3.3], [12.7, 2.6, 12.7], "iron")
    m.cube("pot_gold_rim", [3.0, 5.6, 3.0], [13.0, 6.5, 13.0], "gold")
    m.cube("pot_soil", [3.8, 6.45, 3.8], [12.2, 6.9, 12.2], "soil")

    # --- Trunk ---
    m.cube("trunk", [7.0, 6.5, 7.0], [9.0, 12.5, 9.0], "bark", faces={"up": ("oak_end", "fit"), "down": ("oak_end", "fit")})

    # --- Five bough tiers: 0deg slab + 45deg slab (8-point star) + tapered shoulder slab ---
    tiers = [  # (y_base, size_0, size_45, size_top)
        (8.0, 15.0, 13.0, 11.0),
        (11.5, 12.5, 11.0, 9.0),
        (15.0, 10.0, 9.0, 7.0),
        (18.5, 7.5, 6.8, 5.0),
        (22.0, 5.0, 4.6, 3.0),
    ]
    for i, (yb, s0, s45, st) in enumerate(tiers):
        n = i + 1
        h0 = s0 / 2.0
        m.cube("tier%d_bough" % n, [C - h0, yb, C - h0], [C + h0, yb + 2.25, C + h0], "pine")
        h45 = s45 / 2.0
        m.cube("tier%d_bough_45" % n, [C - h45, yb + 0.3, C - h45], [C + h45, yb + 2.55, C + h45], "pine_dark",
               rot=("y", 45.0, [C, yb + 1.4, C]))
        ht = st / 2.0
        m.cube("tier%d_shoulder" % n, [C - ht, yb + 2.0, C - ht], [C + ht, yb + 3.75, C + ht], "pine")

    # tip leader
    m.cube("tip_leader", [7.1, 25.5, 7.1], [8.9, 28.4, 8.9], "pine_light")

    # --- Drooping cardinal branch tips (X/Z rotation) + stepped diagonal tips (Y45 diamonds) ---
    def cardinal_tips(n, yb, s45, snow=False):
        r = s45 / math.sqrt(2.0)
        inner, outer, wdt = r - 2.6, r + 1.0, 3.0
        y0, y1 = yb + 0.25, yb + 1.5
        ym = (y0 + y1) / 2.0
        specs = [  # (label, from, to, axis, angle, origin)
            ("n", [C - wdt / 2, y0, C - outer], [C + wdt / 2, y1, C - inner], "x", -22.5, [C, ym, C - inner]),
            ("s", [C - wdt / 2, y0, C + inner], [C + wdt / 2, y1, C + outer], "x", 22.5, [C, ym, C + inner]),
            ("e", [C + inner, y0, C - wdt / 2], [C + outer, y1, C + wdt / 2], "z", -22.5, [C + inner, ym, C]),
            ("w", [C - outer, y0, C - wdt / 2], [C - inner, y1, C + wdt / 2], "z", 22.5, [C - inner, ym, C]),
        ]
        for lab, f, t, ax, ang, org in specs:
            m.cube("tier%d_tip_%s" % (n, lab), f, t, "pine_light", rot=(ax, ang, org))
            if snow:
                f2, t2 = list(f), list(t)
                f2[1], t2[1] = y1 - 0.05, y1 + 0.3
                # shrink the snow cap slightly so needles peek out underneath
                k = 0 if ax == "z" else 2
                o = 2 if ax == "z" else 0
                f2[o] += 0.25
                t2[o] -= 0.25
                if lab in ("n", "w"):
                    f2[k] += 0.35
                else:
                    t2[k] -= 0.35
                m.cube("tier%d_snow_%s" % (n, lab), f2, t2, "snow", rot=(ax, ang, org))

    def diagonal_tips(n, yb, s0):
        c = s0 / 2.0 - 0.6
        for lab, sx, sz in (("ne", 1, -1), ("nw", -1, -1), ("se", 1, 1), ("sw", -1, 1)):
            cx, cz = C + sx * c, C + sz * c
            f, t = box_c(cx, yb + 0.15, cz, 2.6, 1.3, 2.6)
            m.cube("tier%d_tip_%s" % (n, lab), f, t, "pine_light", rot=("y", 45.0, [cx, yb + 0.15, cz]))

    cardinal_tips(1, tiers[0][0], tiers[0][2])
    diagonal_tips(1, tiers[0][0], tiers[0][1])
    cardinal_tips(2, tiers[1][0], tiers[1][2])
    diagonal_tips(2, tiers[1][0], tiers[1][1])
    cardinal_tips(3, tiers[2][0], tiers[2][2], snow=True)
    diagonal_tips(4, tiers[3][0], tiers[3][1])
    yb5, st5 = tiers[4][0], tiers[4][3]
    m.cube("tier5_snow_cap", [C - st5 / 2 + 0.2, yb5 + 3.7, C - st5 / 2 + 0.2],
           [C + st5 / 2 - 0.2, yb5 + 4.0, C + st5 / 2 - 0.2], "snow")

    # --- Draped golden tinsel garland: staggered 0deg / 45deg belts read as scalloped swags ---
    for i, (yb, s0, s45, st) in enumerate(tiers[:3]):
        n = i + 1
        hi_lo = (1.35, 0.55) if n % 2 else (0.55, 1.35)
        g0 = s0 / 2.0 + 0.3
        y = yb + hi_lo[0]
        m.cube("tier%d_garland" % n, [C - g0, y, C - g0], [C + g0, y + 0.45, C + g0], "tinsel")
        g45 = s45 / 2.0 + 0.3
        y = yb + 0.3 + hi_lo[1]
        m.cube("tier%d_garland_45" % n, [C - g45, y, C - g45], [C + g45, y + 0.45, C + g45], "tinsel",
               rot=("y", 45.0, [C, y + 0.225, C]))

    # --- Ornament baubles (hang at bough edges between branch tips, all four sides) ---
    def edge_r(s0, s45, phi):
        off = math.radians(abs(((phi + 22.5) % 45.0) - 22.5))  # angle from nearest cardinal
        r0 = (s0 / 2.0) / max(math.cos(off), math.cos(math.radians(45) - off))
        r45 = (s45 / 2.0) / math.cos(math.radians(45) - off) if off < math.radians(45) else s45 / 2.0
        return max(r0, r45)

    colors = ["bauble_red", "bauble_gold", "bauble_cyan", "bauble_silver"]
    baubles = [  # (tier index, phi deg, size)
        (0, 22.5, 1.8), (0, 112.5, 1.8), (0, 202.5, 1.8), (0, 292.5, 1.8),
        (1, 67.5, 1.6), (1, 157.5, 1.6), (1, 337.5, 1.6),
        (2, 22.5, 1.5), (2, 135.0, 1.5), (2, 247.5, 1.5),
        (3, 67.5, 1.3), (3, 225.0, 1.3),
    ]
    for i, (ti, phi, sz) in enumerate(baubles):
        yb, s0, s45, _ = tiers[ti]
        r = edge_r(s0, s45, phi) + 0.05
        a = math.radians(phi)
        cx, cz = C + r * math.cos(a), C + r * math.sin(a)
        f, t = box_c(cx, yb + 0.25, cz, sz, sz, sz)
        m.cube("bauble_%d_%s" % (i, colors[i % 4][7:]), f, t, colors[i % 4], "fit")

    # --- Fairy lights: tiny emissive cubes sitting proud of the bough surfaces ---
    lights = [  # (tier, phi, height above base)
        (0, 67.5, 1.95), (0, 157.5, 1.95), (0, 247.5, 1.95), (0, 337.5, 1.95),
        (1, 22.5, 2.0), (1, 112.5, 2.0), (1, 247.5, 2.0),
        (2, 90.0 - 22.5, 1.9), (2, 292.5, 1.9),
        (3, 157.5, 1.8), (3, 337.5, 1.8),
        (4, 202.5, 1.6),
    ]
    for i, (ti, phi, hy) in enumerate(lights):
        yb, s0, s45, _ = tiers[ti]
        r = edge_r(s0, s45, phi) + 0.15
        a = math.radians(phi)
        cx, cz = C + r * math.cos(a), C + r * math.sin(a)
        f, t = box_c(cx, yb + hy, cz, 0.8, 0.8, 0.8)
        m.cube("fairy_light_%d" % i, f, t, "light_warm" if i % 2 == 0 else "light_amber", "fit",
               emit=15, shade_on=False)

    # --- Sculpted golden star topper ---
    sy = 29.9
    kw = dict(emit=15, shade_on=False)
    m.cube("star_spire", [7.45, 28.0, 7.6], [8.55, 31.8, 8.4], "star", "fit", **kw)
    m.cube("star_arm_x", [6.1, sy - 0.55, 7.6], [9.9, sy + 0.55, 8.4], "star", "fit", **kw)
    m.cube("star_arm_z", [7.6, sy - 0.55, 6.1], [8.4, sy + 0.55, 9.9], "star", "fit", **kw)
    m.cube("star_diag_xy", [7.0, sy - 1.0, 7.7], [9.0, sy + 1.0, 8.3], "star", "fit", rot=("z", 45.0, [C, sy, C]), **kw)
    m.cube("star_diag_zy", [7.7, sy - 1.0, 7.0], [8.3, sy + 1.0, 9.0], "star", "fit", rot=("x", 45.0, [C, sy, C]), **kw)
    m.cube("star_core", [7.3, sy - 0.7, 7.3], [8.7, sy + 0.7, 8.7], "star_core", "fit", **kw)

    display = {
        "gui": {"rotation": [25, 225, 0], "translation": [0, -3.6, 0], "scale": [0.42, 0.42, 0.42]},
        "ground": {"rotation": [0, 0, 0], "translation": [0, 1.5, 0], "scale": [0.2, 0.2, 0.2]},
        "fixed": {"rotation": [0, 180, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]},
        "thirdperson_righthand": {"rotation": [75, 45, 0], "translation": [0, 0.5, 1.5], "scale": [0.22, 0.22, 0.22]},
        "thirdperson_lefthand": {"rotation": [75, 45, 0], "translation": [0, 0.5, 1.5], "scale": [0.22, 0.22, 0.22]},
        "firstperson_righthand": {"rotation": [0, 45, 0], "translation": [0, -2.5, 0], "scale": [0.24, 0.24, 0.24]},
        "firstperson_lefthand": {"rotation": [0, 225, 0], "translation": [0, -2.5, 0], "scale": [0.24, 0.24, 0.24]},
        "head": {"rotation": [0, 0, 0], "translation": [0, 10.5, 0], "scale": [0.55, 0.55, 0.55]},
    }
    return m, display


# --------------------------------------------------------------------------------------
# 2. HOLIDAY WREATH  (front faces -Z / north, back flush at z ~15.9)
# --------------------------------------------------------------------------------------


def build_wreath():
    atlas = {
        "pine": (0, 0, 16, 16, lambda c, R, r: p_pine(c, R, r, **PINE)),
        "pine_dark": (16, 0, 16, 16, lambda c, R, r: p_pine(c, R, r, **PINE_DARK)),
        "pine_light": (32, 0, 16, 16, lambda c, R, r: p_pine(c, R, r, **PINE_LIGHT)),
        "velvet": (48, 0, 16, 16, lambda c, R, r: p_velvet(c, R, r, hexc("B5141F"), hexc("FF7A82"), hexc("5E0712"))),
        "velvet_dark": (0, 16, 16, 8, lambda c, R, r: p_velvet(c, R, r, hexc("6E0A14"), hexc("B0303A"), hexc("32030A"), 4)),
        "gold_ribbon": (0, 24, 16, 4, lambda c, R, r: p_gold(c, R, r, hexc("E2B040"), hexc("FFF0A0"), hexc("9A6A16"))),
        "gold": (0, 28, 16, 4, p_gold),
        "holly": (16, 16, 8, 8, p_holly),
        "berry": (24, 16, 4, 4, lambda c, R, r: p_sphere(c, R, r, hexc("E0182C"))),
        "twinkle": (28, 16, 4, 4, lambda c, R, r: p_glow(c, R, r, hexc("FFFBEA"), hexc("FFC04A"))),
        "pinecone": (32, 16, 8, 8, p_pinecone),
        "bell": (40, 16, 8, 8, p_bell),
        "velvet_tail": (48, 16, 8, 16, p_velvet_tail),
    }
    m = Model("holiday_wreath", atlas, ppu=2.0, seed=SEED + 2)
    CX, CY = 8.0, 8.0

    def ring_pt(theta, r):
        a = math.radians(theta)
        return CX + r * math.cos(a), CY + r * math.sin(a)

    # --- Main pine ring: 8 tangent segments with alternating depth ---
    for k in range(8):
        th = 45.0 * k
        cx, cy = ring_pt(th, 5.25)
        z0 = 12.4 if k % 2 == 0 else 12.9
        f, t, rot = line_box(cx, cy, z0, 15.9, 5.5, 3.4, th + 90.0)
        m.cube("ring_%03d" % int(th), f, t, "pine" if k % 2 == 0 else "pine_dark", rot=rot)

    # --- Fluffy front layer offset by 22.5 deg (fills the octagon into a round, plush ring) ---
    for k in range(8):
        th = 22.5 + 45.0 * k
        cx, cy = ring_pt(th, 5.05)
        z0 = 11.35 if k % 2 == 0 else 11.75
        f, t, rot = line_box(cx, cy, z0, 13.8, 4.3, 2.6, th + 90.0)
        m.cube("ring_front_%05.1f" % th, f, t, "pine_light" if k % 2 == 0 else "pine", rot=rot)

    # --- Outer needle tufts poking out radially (breaks the silhouette) ---
    for k in range(8):
        th = 45.0 * k + (22.5 if k % 2 else 0.0)
        cx, cy = ring_pt(th, 6.35)
        f, t, rot = line_box(cx, cy, 13.0, 15.5, 1.9, 1.7, th)
        m.cube("tuft_%05.1f" % th, f, t, "pine_dark" if k % 2 else "pine_light", rot=rot)

    # --- Holly clusters: two glossy leaves + red berry trio ---
    for i, th in enumerate((95.0, 18.0, 162.0, 212.0)):
        cx, cy = ring_pt(th, 5.3)
        z0, z1 = 10.95, 11.4
        for side, (ox, ang) in enumerate(((-1.05, -22.5), (1.05, 22.5))):
            f, t, rot = line_box(cx + ox, cy + 0.35, z0, z1, 2.5, 1.1, ang)
            m.cube("holly_%d_leaf_%d" % (i, side), f, t, "holly", "fit", rot=rot)
        for j, (bx, by) in enumerate(((-0.45, -0.15), (0.45, -0.15), (0.0, 0.6))):
            f, t = box_c(cx + bx, cy + by, 10.75, 0.85, 0.85, 0.85)
            m.cube("holly_%d_berry_%d" % (i, j), f, t, "berry", "fit")

    # --- Pinecones (body + tapered tip, angled) ---
    for i, (th, ang) in enumerate(((52.0, -22.5), (132.0, 22.5), (338.0, 22.5))):
        cx, cy = ring_pt(th, 5.0)
        org = [cx, cy, 11.7]
        m.cube("pinecone_%d" % i, [cx - 0.8, cy - 1.2, 10.9], [cx + 0.8, cy + 1.2, 12.5], "pinecone", "fit",
               rot=("z", ang, org))
        m.cube("pinecone_%d_tip" % i, [cx - 0.5, cy - 1.85, 11.2], [cx + 0.5, cy - 1.15, 12.2], "pinecone", "fit",
               frac=(0.0, 0.5, 1.0, 1.0), rot=("z", ang, org))

    # --- Gold jingle bells (body, flared lip, hanger loop) ---
    for i, (th, r) in enumerate(((243.0, 3.3), (297.0, 3.3), (120.0, 5.6))):
        cx, cy = ring_pt(th, r)
        m.cube("bell_%d" % i, [cx - 0.65, cy - 0.5, 10.6], [cx + 0.65, cy + 0.8, 11.9], "bell", "fit")
        m.cube("bell_%d_lip" % i, [cx - 0.85, cy - 0.85, 10.4], [cx + 0.85, cy - 0.4, 12.1], "gold", "fit")
        m.cube("bell_%d_loop" % i, [cx - 0.25, cy + 0.75, 11.0], [cx + 0.25, cy + 1.2, 11.5], "gold", "fit")

    # --- Red velvet bow at the bottom (theta = 270) ---
    by = 3.0
    m.cube("bow_knot", [7.1, by - 0.95, 9.85], [8.9, by + 0.85, 11.6], "velvet", "fit")
    m.cube("bow_loop_left", [3.6, by - 0.95, 10.2], [7.4, by + 1.55, 12.0], "velvet", "fit",
           rot=("z", -22.5, [5.5, by + 0.3, 11.1]))
    m.cube("bow_loop_right", [8.6, by - 0.95, 10.2], [12.4, by + 1.55, 12.0], "velvet", "fit",
           rot=("z", 22.5, [10.5, by + 0.3, 11.1]))
    m.cube("bow_fold_left", [4.3, by - 0.3, 9.9], [6.3, by + 0.9, 10.3], "velvet_dark", "fit",
           rot=("z", -22.5, [5.5, by + 0.3, 11.1]))
    m.cube("bow_fold_right", [9.7, by - 0.3, 9.9], [11.7, by + 0.9, 10.3], "velvet_dark", "fit",
           rot=("z", 22.5, [10.5, by + 0.3, 11.1]))
    tail_top = by - 0.4
    m.cube("bow_tail_left", [6.2, tail_top - 3.3, 10.3], [7.6, tail_top, 11.0], "velvet_tail", "fit",
           rot=("z", -22.5, [6.9, tail_top, 10.65]))
    m.cube("bow_tail_right", [8.4, tail_top - 3.3, 10.3], [9.8, tail_top, 11.0], "velvet_tail", "fit",
           rot=("z", 22.5, [9.1, tail_top, 10.65]))
    m.cube("bow_tail_left_trim", [6.0, tail_top - 3.2, 10.2], [6.3, tail_top - 0.2, 10.9], "gold", "fit",
           rot=("z", -22.5, [6.9, tail_top, 10.65]))
    m.cube("bow_tail_right_trim", [9.7, tail_top - 3.2, 10.2], [10.0, tail_top - 0.2, 10.9], "gold", "fit",
           rot=("z", 22.5, [9.1, tail_top, 10.65]))

    # --- Golden ribbon spiral wrap: thin bands crossing the ring at +22.5 deg to the radial ---
    for i, th in enumerate((0.0, 45.0, 90.0, 135.0, 180.0, 315.0)):
        cx, cy = ring_pt(th + 9.0, 5.25)
        f, t, rot = line_box(cx, cy, 12.15, 15.85, 4.1, 0.5, th + 22.5)
        m.cube("ribbon_wrap_%d" % i, f, t, "gold_ribbon", rot=rot)

    # --- Warm twinkle lights tucked into the pines ---
    for i, (th, r) in enumerate(((35.0, 6.4), (74.0, 4.0), (140.0, 6.5), (188.0, 4.1), (232.0, 6.5), (350.0, 4.1))):
        cx, cy = ring_pt(th, r)
        f, t = box_c(cx, cy, 11.15, 0.6, 0.6, 0.6)
        m.cube("twinkle_%d" % i, f, t, "twinkle", "fit", emit=12, shade_on=False)

    display = {
        "gui": {"rotation": [0, 180, 0], "translation": [0, 0.4, 0], "scale": [0.92, 0.92, 0.92]},
        "ground": {"rotation": [0, 0, 0], "translation": [0, 2.5, 0], "scale": [0.3, 0.3, 0.3]},
        "fixed": {"rotation": [0, 180, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]},
        "thirdperson_righthand": {"rotation": [75, 180, 0], "translation": [0, 2.5, -1.5], "scale": [0.4, 0.4, 0.4]},
        "thirdperson_lefthand": {"rotation": [75, 180, 0], "translation": [0, 2.5, -1.5], "scale": [0.4, 0.4, 0.4]},
        "firstperson_righthand": {"rotation": [0, 170, 0], "translation": [1, 2, -2], "scale": [0.5, 0.5, 0.5]},
        "firstperson_lefthand": {"rotation": [0, 190, 0], "translation": [1, 2, -2], "scale": [0.5, 0.5, 0.5]},
        "head": {"rotation": [0, 180, 0], "translation": [0, 12, 4], "scale": [0.75, 0.75, 0.75]},
    }
    return m, display


# --------------------------------------------------------------------------------------
# 3. STRING LIGHTS  (tileable x = 0..16, back at z = 15.8, catenary y 13.5 -> 9.6 -> 13.5)
# --------------------------------------------------------------------------------------


def build_string_lights():
    atlas = {
        "cord": (0, 0, 16, 4, lambda c, R, r: p_cord(c, R, r, hexc("22382A"), hexc("4A6A52"), hexc("101A14"))),
        "cord_dark": (0, 4, 16, 4, lambda c, R, r: p_cord(c, R, r, hexc("1A2420"), hexc("3A4C42"), hexc("0A100C"))),
        "brass": (0, 8, 8, 8, p_brass),
        "socket": (8, 8, 8, 8, p_socket),
        "pine": (16, 0, 16, 16, lambda c, R, r: p_pine(c, R, r, **PINE)),
        "pine_light": (32, 0, 16, 16, lambda c, R, r: p_pine(c, R, r, **PINE_LIGHT)),
        "clip": (48, 0, 8, 8, lambda c, R, r: p_iron(c, R, r, rivets=False)),
        "berry": (56, 0, 4, 4, lambda c, R, r: p_sphere(c, R, r, hexc("D8142A"))),
        "bulb_red": (0, 16, 8, 16, lambda c, R, r: p_bulb(c, R, r, hexc("E0142C"), hexc("FF9A9A"))),
        "bulb_green": (8, 16, 8, 16, lambda c, R, r: p_bulb(c, R, r, hexc("14B04A"), hexc("A8FFC0"))),
        "bulb_amber": (16, 16, 8, 16, lambda c, R, r: p_bulb(c, R, r, hexc("FFA412"), hexc("FFF0A8"))),
        "bulb_blue": (24, 16, 8, 16, lambda c, R, r: p_bulb(c, R, r, hexc("1E5AF0"), hexc("A8D0FF"))),
        "bulb_white": (32, 16, 8, 16, lambda c, R, r: p_bulb(c, R, r, hexc("FFE6B8"), hexc("FFFFFF"))),
    }
    m = Model("string_lights", atlas, ppu=2.0, seed=SEED + 3)

    pts = [(0.0, 13.5), (2.25, 11.25), (6.25, 9.593), (9.75, 9.593), (13.75, 11.25), (16.0, 13.5)]

    def cord_y(x):
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            if xa <= x <= xb:
                return ya + (yb - ya) * (x - xa) / (xb - xa)
        return pts[-1][1]

    # --- Twisted two-strand cord built from angled segments ---
    for i, ((xa, ya), (xb, yb)) in enumerate(zip(pts, pts[1:])):
        ang = math.degrees(math.atan2(yb - ya, xb - xa))
        ang = min(VALID_ANGLES, key=lambda a: abs(a - ang))
        L = math.hypot(xb - xa, yb - ya) + 0.4
        mx, my = (xa + xb) / 2.0, (ya + yb) / 2.0
        f, t, rot = line_box(mx, my, 14.55, 15.05, L, 0.45, ang)
        m.cube("cord_%d" % i, f, t, "cord", rot=rot)
        f, t, rot = line_box(mx, my + 0.14, 14.9, 15.35, L - 0.1, 0.3, ang)
        m.cube("cord_twist_%d" % i, f, t, "cord_dark", rot=rot)

    # --- Pine garland sprigs with mounting clip + berry at both ends (mirror for seamless tiling) ---
    def sprig(mirror):
        def X(x):
            return 16.0 - x if mirror else x

        def A(a):
            return -a if mirror else a

        def span(x0, x1):
            return (min(X(x0), X(x1)), max(X(x0), X(x1)))

        tag = "right" if mirror else "left"
        a0, a1 = span(0.0, 2.7)
        m.cube("sprig_%s_upper" % tag, [a0, 13.75, 14.3], [a1, 14.75, 15.7], "pine_light",
               rot=("z", A(22.5), [X(0.0), 14.25, 15.0]))
        a0, a1 = span(0.0, 2.3)
        m.cube("sprig_%s_lower" % tag, [a0, 13.0, 14.5], [a1, 13.9, 15.75], "pine",
               rot=("z", A(-22.5), [X(0.0), 13.45, 15.1]))
        a0, a1 = span(0.3, 1.25)
        m.cube("sprig_%s_crest" % tag, [a0, 13.9, 14.7], [a1, 15.9, 15.75], "pine",
               rot=("z", A(-22.5), [X(0.75), 13.9, 15.2]))
        a0, a1 = span(0.15, 1.25)
        m.cube("clip_%s" % tag, [a0, 12.9, 15.0], [a1, 14.2, 15.8], "clip")
        a0, a1 = span(1.35, 2.0)
        m.cube("sprig_%s_berry" % tag, [a0, 14.15, 14.2], [a1, 14.8, 14.85], "berry", "fit")

    sprig(False)
    sprig(True)

    # --- Five vintage C9 bulbs, evenly spaced (3.2) so neighbouring blocks tile seamlessly ---
    bulbs = [(1.6, "bulb_red", -22.5), (4.8, "bulb_green", -22.5), (8.0, "bulb_amber", 0.0),
             (11.2, "bulb_blue", 22.5), (14.4, "bulb_white", 22.5)]
    zc = 14.6
    for i, (bx, mat, tilt) in enumerate(bulbs):
        top = cord_y(bx) + 0.1
        rot = None if tilt == 0.0 else ("z", tilt, [bx, top, zc])
        parts = [  # (name, half width, y_top offset, y_bottom offset, material, mode, frac, glass)
            ("cap", 0.45, 0.0, -0.6, "socket", "tile", None, False),
            ("collar", 0.575, -0.55, -1.05, "brass", "tile", None, False),
            ("neck", 0.45, -1.0, -1.45, mat, "fit", (0.0, 0.0, 1.0, 0.18), True),
            ("body", 0.85, -1.4, -2.7, mat, "fit", (0.0, 0.18, 1.0, 0.72), True),
            ("lower", 0.625, -2.65, -3.2, mat, "fit", (0.0, 0.72, 1.0, 0.9), True),
            ("tip", 0.3, -3.15, -3.55, mat, "fit", (0.0, 0.9, 1.0, 1.0), True),
        ]
        for pname, hw, yt, ybm, pm, mode, frac, glass in parts:
            f = [bx - hw, top + ybm, zc - hw]
            t = [bx + hw, top + yt, zc + hw]
            kw = dict(emit=15, shade_on=False) if glass else {}
            m.cube("bulb_%d_%s" % (i, pname), f, t, pm, mode, frac=frac, rot=rot, **kw)

    display = {
        "gui": {"rotation": [0, 180, 0], "translation": [0, -1.2, 0], "scale": [0.95, 0.95, 0.95]},
        "ground": {"rotation": [0, 0, 0], "translation": [0, 2, 0], "scale": [0.3, 0.3, 0.3]},
        "fixed": {"rotation": [0, 180, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]},
        "thirdperson_righthand": {"rotation": [75, 180, 0], "translation": [0, 1, -2], "scale": [0.4, 0.4, 0.4]},
        "thirdperson_lefthand": {"rotation": [75, 180, 0], "translation": [0, 1, -2], "scale": [0.4, 0.4, 0.4]},
        "firstperson_righthand": {"rotation": [0, 170, 0], "translation": [1, 0, -2], "scale": [0.5, 0.5, 0.5]},
        "firstperson_lefthand": {"rotation": [0, 190, 0], "translation": [1, 0, -2], "scale": [0.5, 0.5, 0.5]},
        "head": {"rotation": [0, 180, 0], "translation": [0, 8, 4], "scale": [0.8, 0.8, 0.8]},
    }
    return m, display


# --------------------------------------------------------------------------------------
# Output + validation
# --------------------------------------------------------------------------------------


def write(model, display):
    mid = model.id
    cv = model.paint()
    png = cv.png_bytes()
    model_json = {
        "credit": "BlimpCustoms - generated by tools/gen_models_opus.py",
        "texture_size": [TEX, TEX],
        "textures": {"tex": "%s:item/%s" % (NAMESPACE, mid), "particle": "%s:item/%s" % (NAMESPACE, mid)},
        "elements": model.elements,
        "display": display,
    }
    item_json = {"model": {"type": "minecraft:model", "model": "%s:item/%s" % (NAMESPACE, mid)}}
    paths = {
        "item": os.path.join(NS_DIR, "items", mid + ".json"),
        "model": os.path.join(NS_DIR, "models", "item", mid + ".json"),
        "texture": os.path.join(NS_DIR, "textures", "item", mid + ".png"),
    }
    for p in paths.values():
        os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(paths["item"], "w", encoding="utf-8") as fh:
        json.dump(item_json, fh, indent=2)
        fh.write("\n")
    with open(paths["model"], "w", encoding="utf-8") as fh:
        json.dump(model_json, fh, indent=1)
        fh.write("\n")
    with open(paths["texture"], "wb") as fh:
        fh.write(png)
    return paths


def validate(mid, paths, lo_cubes=45, hi_cubes=95):
    errs = []
    with open(paths["item"], encoding="utf-8") as fh:
        item = json.load(fh)
    if item != {"model": {"type": "minecraft:model", "model": "%s:item/%s" % (NAMESPACE, mid)}}:
        errs.append("item definition mismatch")
    with open(paths["model"], encoding="utf-8") as fh:
        model = json.load(fh)
    with open(paths["texture"], "rb") as fh:
        data = fh.read()
    try:
        w, h, rows = decode_png_rgba(data)
        if (w, h) != (TEX, TEX):
            errs.append("texture size %dx%d" % (w, h))
    except Exception as exc:  # noqa: BLE001
        errs.append("png: %s" % exc)
        rows = None
    if model.get("texture_size") != [TEX, TEX]:
        errs.append("texture_size")
    tx = model.get("textures", {})
    if tx.get("tex") != "%s:item/%s" % (NAMESPACE, mid) or tx.get("particle") != tx.get("tex"):
        errs.append("textures block")
    for k in ("gui", "ground", "fixed", "thirdperson_righthand", "firstperson_righthand", "head"):
        d = model.get("display", {}).get(k)
        if not d:
            errs.append("missing display." + k)
            continue
        if any(abs(v) > 80 for v in d["translation"]) or any(v > 4 or v < -4 for v in d["scale"]):
            errs.append("display.%s out of range" % k)

    els = model["elements"]
    if not (lo_cubes <= len(els) <= hi_cubes):
        errs.append("cube count %d outside [%d, %d]" % (len(els), lo_cubes, hi_cubes))
    lo = [1e9] * 3
    hi = [-1e9] * 3
    emissive = 0
    for i, el in enumerate(els):
        tag = "%s#%d(%s)" % (mid, i, el.get("name"))
        f, t = el["from"], el["to"]
        for a in range(3):
            if not (-16 <= f[a] <= 32 and -16 <= t[a] <= 32):
                errs.append("%s coord out of [-16,32]" % tag)
            if not (t[a] - f[a] >= 0.25 - 1e-9):
                errs.append("%s axis %d thickness %.3f < 0.25" % (tag, a, t[a] - f[a]))
            lo[a] = min(lo[a], f[a])
            hi[a] = max(hi[a], t[a])
        r = el.get("rotation")
        if r:
            if float(r["angle"]) not in VALID_ANGLES or r["axis"] not in ("x", "y", "z"):
                errs.append("%s bad rotation %r" % (tag, r))
            if any(not (-16 <= v <= 32) for v in r["origin"]):
                errs.append("%s rotation origin out of range" % tag)
        le = el.get("light_emission", 0)
        if not (isinstance(le, int) and 0 <= le <= 15):
            errs.append("%s light_emission %r" % (tag, le))
        if le or el.get("shade") is False:
            emissive += 1
        faces = el.get("faces", {})
        if set(faces) != set(FACES):
            errs.append("%s faces %r" % (tag, sorted(faces)))
        for fn, fc in faces.items():
            uv = fc.get("uv")
            if fc.get("texture") != "#tex":
                errs.append("%s/%s texture ref" % (tag, fn))
            if not uv or len(uv) != 4 or any(not (0.0 <= v <= 16.0) for v in uv) or not (uv[0] < uv[2] and uv[1] < uv[3]):
                errs.append("%s/%s bad uv %r" % (tag, fn, uv))
                continue
            if rows is not None:  # every sampled texel must be opaque
                s = TEX / 16.0
                x0, y0 = int(math.floor(uv[0] * s + 1e-6)), int(math.floor(uv[1] * s + 1e-6))
                x1, y1 = int(math.ceil(uv[2] * s - 1e-6)), int(math.ceil(uv[3] * s - 1e-6))
                for yy in range(y0, max(y1, y0 + 1)):
                    for xx in range(x0, max(x1, x0 + 1)):
                        if rows[yy][xx][3] != 255:
                            errs.append("%s/%s samples transparent texel" % (tag, fn))
                            break
    return errs, len(els), emissive, lo, hi, len(data)


def main():
    builders = (build_tree, build_wreath, build_string_lights)
    failed = False
    print("BlimpCustoms hero models (gen_models_opus.py)")
    for b in builders:
        model, display = b()
        paths = write(model, display)
        errs, n, emissive, lo, hi, nbytes = validate(model.id, paths)
        status = "OK " if not errs else "ERR"
        print("  [%s] %-15s %3d cubes (%2d emissive) | bbox x[%.2f..%.2f] y[%.2f..%.2f] z[%.2f..%.2f] | png %d B"
              % (status, model.id, n, emissive, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], nbytes))
        for k in ("item", "model", "texture"):
            print("        %-7s %s" % (k, os.path.relpath(paths[k], ROOT)))
        for e in errs[:40]:
            print("        ERROR:", e)
        failed = failed or bool(errs)
    if failed:
        print("VALIDATION FAILED")
        sys.exit(1)
    print("All 3 models passed validation.")


if __name__ == "__main__":
    main()
