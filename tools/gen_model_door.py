#!/usr/bin/env python3
"""
BlimpCustoms - `wreath_door` generator.

A festive dark-walnut cabin door (exact Minecraft door footprint: x 0..16, y 0..32, slab z 13..16,
front facing -Z / north) with recessed raised lower panels, an arched planked upper panel framed by
bevelled molding, forged-iron strap hinges, brass lever handles + keyhole escutcheons on both sides,
a frosted snow sill, and a lush evergreen wreath (holly, jingle bells, fairy lights, velvet bow) hung
from a brass nail on a red ribbon.

Pure Python 3 stdlib (zlib/struct/json/math/random), fixed seed. Writes:
  resourcepack/assets/blimpcustoms/items/wreath_door.json
  resourcepack/assets/blimpcustoms/models/item/wreath_door.json
  resourcepack/assets/blimpcustoms/textures/item/wreath_door.png   (64x64 RGBA pixel-art atlas)
and then re-reads all three and runs strict checks (exit code 1 on any failure).

Run:  python3 tools/gen_model_door.py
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
MODEL_ID = "wreath_door"
TEX = 64
VALID_ANGLES = (-45.0, -22.5, 0.0, 22.5, 45.0)
FACES = ("north", "south", "east", "west", "up", "down")
SEED = 0xD00E + 2026
CUBE_RANGE = (60, 90)
FIXED_DISPLAY = {"rotation": [0, 180, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]}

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
# Canvas + lossless PNG writer / reader
# --------------------------------------------------------------------------------------


class Canvas:
    def __init__(self, w=TEX, h=TEX):
        self.w, self.h = w, h
        self.px = [[(0, 0, 0, 0) for _ in range(w)] for _ in range(h)]

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = c if len(c) == 4 else rgba(c)

    def png_bytes(self):
        raw = bytearray()
        for row in self.px:
            raw.append(0)
            for p in row:
                raw.extend(p)

        def chunk(tag, data):
            body = tag + data
            return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 6, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def decode_png_rgba(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "bad PNG signature"
    pos, idat, w, h = 8, b"", 0, 0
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
# Material painters  (each paints region R = (x, y, w, h))
# --------------------------------------------------------------------------------------


def each(R):
    x0, y0, w, h = R
    for y in range(h):
        for x in range(w):
            yield x, y, x0 + x, y0 + y


WALNUT = dict(base=hexc("6A4126"), dark=hexc("40250F"), light=hexc("8F5C35"), deep=hexc("2C190A"))


def p_walnut(cv, R, rng, vertical=True, tone=1.0, knot=False, frost=False):
    """Dark spruce/walnut boards: per-fibre tone, long wavy grain streaks, pores, optional knot/frost."""
    x0, y0, w, h = R
    n_across, n_along = (w, h) if vertical else (h, w)
    fib = [rng.uniform(-0.07, 0.07) for _ in range(n_across)]
    ph = [rng.uniform(0, 6.28) for _ in range(n_across)]
    streaks = set()
    for _ in range(int(n_across * n_along * 0.03) + 1):
        a, b0 = rng.randrange(n_across), rng.randrange(n_along)
        for k in range(rng.randint(3, 7)):
            streaks.add((a, (b0 + k) % n_along))
    shines = set()
    for _ in range(int(n_across * n_along * 0.02) + 1):
        a, b0 = rng.randrange(n_across), rng.randrange(n_along)
        for k in range(rng.randint(2, 4)):
            shines.add((a, (b0 + k) % n_along))
    ka, kb = rng.uniform(1.5, n_across - 2.5), rng.uniform(2, n_along - 3)
    for x, y, X, Y in each(R):
        a, b = (x, y) if vertical else (y, x)
        wave = math.sin(b * 0.38 + ph[a] + 0.9 * math.sin(a * 1.7))
        c = mix(WALNUT["base"], WALNUT["dark"], 0.32 + 0.22 * wave)
        c = shade(c, 1.0 + fib[a])
        if (a, b) in streaks:
            c = mix(c, WALNUT["deep"], 0.55)
        elif (a, b) in shines:
            c = mix(c, WALNUT["light"], 0.6)
        if knot:
            d = math.hypot(a - ka, (b - kb) * 0.6)
            if d < 0.7:
                c = mix(WALNUT["deep"], WALNUT["dark"], 0.3)
            elif d < 1.6:
                c = mix(c, WALNUT["light"], 0.35)
        if rng.random() < 0.035:
            c = shade(c, 0.8)  # pores
        c = shade(c, tone * (1.0 + rng.uniform(-0.03, 0.03)))
        if frost:
            fy = y / max(1, h - 1)  # rime creeping up from the sill
            if rng.random() < fy ** 2 * 0.85:
                c = mix(c, hexc("E6F0FA"), 0.55 + 0.4 * rng.random())
            elif fy > 0.6:
                c = mix(c, hexc("9FB4C8"), 0.18)
            if y == 0:
                c = shade(c, 1.18)  # top edge catch-light
        cv.set(X, Y, c)


def p_planks(cv, R, rng, wreath_shadow):
    """Upper panel: vertical tongue-and-groove planks with an arched top vignette.
    The front copy carries a soft ambient-occlusion halo where the wreath hangs."""
    x0, y0, w, h = R
    phs = [rng.uniform(0, 6.28) for _ in range(w)]
    for x, y, X, Y in each(R):
        col = x % 4
        g = math.sin(y * 0.9 + phs[x - col] + col * 0.7)
        c = mix(hexc("74472A"), WALNUT["dark"], 0.25 + 0.25 * g)
        if col == 0:
            c = hexc("2A170A")  # groove
        elif col == 1:
            c = mix(c, hexc("A26C40"), 0.45)  # tongue catch-light
        elif col == 3:
            c = shade(c, 0.86)
        # arched vignette: darken the top corners (matches the spandrels)
        u, v = (x + 0.5) / w, (y + 0.5) / h
        arch = math.hypot((u - 0.5) * 1.15, max(0.0, 0.45 - v) * 1.3)
        if arch > 0.52:
            c = shade(c, 0.82)
        if wreath_shadow:
            # wreath centre in panel space: u=0.5, v=(29-22.5)/12; ring radius ~3.4u over 10x12 units
            du, dv = (u - 0.5) * 10.0, (v - 6.5 / 12.0) * 12.0
            r = math.hypot(du, dv)
            ao = math.exp(-((r - 3.6) / 1.5) ** 2) * 0.32 + (0.12 if r < 2.2 else 0.0)
            c = shade(c, 1.0 - ao)
        cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.04, 0.04)))


def p_raised_panel(cv, R, rng):
    """Raised field with a bevel: catch-light top/left, shadow bottom/right, glowing centre grain."""
    x0, y0, w, h = R
    ph = rng.uniform(0, 6.28)
    for x, y, X, Y in each(R):
        g = math.sin((x + 0.7 * math.sin(y * 0.5 + ph)) * 2.0)
        c = mix(hexc("7A4C2C"), WALNUT["dark"], 0.25 + 0.25 * g)
        cx = abs(x - (w - 1) / 2.0) / (w / 2.0)
        cy = abs(y - (h - 1) / 2.0) / (h / 2.0)
        c = mix(c, hexc("9C673C"), 0.25 * (1 - max(cx, cy)))
        if x == 0 or y == 0:
            c = hexc("B07B48")  # bevel catch-light
        elif x == w - 1 or y == h - 1:
            c = hexc("2E1A0B")  # bevel shadow
        elif x == 1 or y == 1:
            c = mix(c, hexc("B07B48"), 0.35)
        elif x == w - 2 or y == h - 2:
            c = shade(c, 0.75)
        cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.04, 0.04)))


def p_molding(cv, R, rng, vertical):
    """Ogee molding profile: bright bead, mid cove, dark fillet across the short axis."""
    x0, y0, w, h = R
    prof = [hexc("C08850"), hexc("9A6436"), hexc("6E4324"), hexc("3A2210")]
    for x, y, X, Y in each(R):
        a, b = (x, y) if vertical else (y, x)
        n = w if vertical else h
        c = prof[min(3, int(a * 4 / n))]
        c = mix(c, WALNUT["dark"], 0.15 * (0.5 + 0.5 * math.sin(b * 1.3)))
        cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.05, 0.05)))


def p_forged_iron(cv, R, rng):
    """Hammered black iron: mottled peen marks and a top-edge sheen."""
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        c = mix(hexc("3A3B40"), hexc("1E1F23"), rng.random() * 0.7)
        if (x * 3 + y * 5) % 7 == 0:
            c = hexc("55575F")  # peen highlight
        if y == 0:
            c = mix(c, hexc("7D808A"), 0.5)
        if y == h - 1:
            c = hexc("141518")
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
            c = mix(c, spec, min(1.0, lam ** 18 * 1.4))
            if d2 > 0.82:
                c = mix(c, shade(base, 0.45), 0.5)
        else:
            c = shade(base, 0.32)
        cv.set(X, Y, c)


def p_brass_plate(cv, R, rng):
    """Escutcheon: polished brass with bevelled rim, two screws and a keyhole in the lower third."""
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        t = (x + y * 0.5) / (w + h * 0.5)
        c = mix(hexc("F2CF6E"), hexc("9C6E1E"), t)
        if abs(x - y * 0.5 - 1) < 0.8:
            c = mix(c, hexc("FFF4C4"), 0.5)  # diagonal polish streak
        if x == 0 or y == 0:
            c = hexc("FFE9A0")
        elif x == w - 1 or y == h - 1:
            c = hexc("6E4A10")
        cv.set(X, Y, c)
    cx = w // 2
    for sy in (1, h - 2):  # screws
        cv.set(x0 + cx - 1, y0 + sy, hexc("5A3E0C"))
        cv.set(x0 + cx, y0 + sy, hexc("C89A3C"))
    ky = int(h * 0.68)
    for (dx, dy) in ((-1, 0), (0, 0), (-1, 1), (0, 1), (-1, 2), (0, 2), (-1, 3), (0, 3)):
        cv.set(x0 + cx + dx, y0 + ky + dy, hexc("140C02") if dy < 2 or dx == 0 else hexc("2A1A06"))
    cv.set(x0 + cx - 2, y0 + ky, hexc("7A5414"))
    cv.set(x0 + cx + 1, y0 + ky, hexc("7A5414"))


def p_brass(cv, R, rng):
    p_sphere(cv, R, rng, hexc("E0B04A"), hexc("FFF6D0"), metallic=True)


def p_snow(cv, R, rng):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        t = y / max(1, h - 1)
        c = mix(hexc("F7FBFF"), hexc("C6D7EE"), t * 0.85 + rng.uniform(-0.12, 0.12))
        if rng.random() < 0.07:
            c = hexc("FFFFFF")
        if rng.random() < 0.05:
            c = hexc("A9C0E0")
        if rng.random() < 0.025:
            c = hexc("D8F2FF")  # ice glint
        cv.set(X, Y, c)


def p_pine(cv, R, rng, base, light, dark, hi, deep):
    x0, y0, w, h = R
    grid = [[None] * w for _ in range(h)]
    for x, y, _, _ in each(R):
        grid[y][x] = shade(base, 1.07 - 0.16 * (y / max(1, h - 1)) + rng.uniform(-0.06, 0.06))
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


def p_glow(cv, R, rng, center, edge):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        cx = (x + 0.5) / w * 2 - 1
        cy = (y + 0.5) / h * 2 - 1
        d = min(1.0, math.hypot(cx, cy) / 1.25)
        cv.set(X, Y, mix(center, edge, d * d))


def p_gold(cv, R, rng):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        t = y / max(1, h - 1)
        band = math.exp(-((t - 0.28) / 0.16) ** 2)
        c = mix(mix(hexc("D9A53A"), hexc("8F5E14"), t * 0.8), hexc("FFE58A"), band * 0.75)
        if rng.random() < 0.05:
            c = hexc("FFF6C8")
        cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.05, 0.05)))


def p_velvet(cv, R, rng, base=hexc("B5141F"), sheen=hexc("FF7A82"), dark=hexc("5E0712"), fold_step=5):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        t = (x + y) / float(w + h - 2)
        band = math.exp(-((t - 0.36) / 0.11) ** 2) + 0.45 * math.exp(-((t - 0.74) / 0.07) ** 2)
        c = mix(base, sheen, 0.55 * band)
        if (x - y) % fold_step == 0:
            c = mix(c, dark, 0.45)
        elif (x - y) % fold_step == 1:
            c = mix(c, sheen, 0.12)
        cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.05, 0.05)))


def p_velvet_tail(cv, R, rng):
    x0, y0, w, h = R
    p_velvet(cv, R, rng, hexc("A8121F"), hexc("F06A74"), hexc("5C0610"))
    for x, y, X, Y in each(R):
        if x == 0 or x == w - 1:
            cv.set(X, Y, hexc("F2C04A") if y % 3 else hexc("FFF0A6"))  # gold trim
        elif x == 1 or x == w - 2:
            cv.set(X, Y, hexc("9C6A12"))
        if y >= h - 3 and abs(x - (w - 1) / 2.0) <= (y - (h - 3)) + 0.5:
            cv.set(X, Y, hexc("3A040A"))  # swallow-tail notch


def p_holly(cv, R, rng):
    x0, y0, w, h = R
    for x, y, X, Y in each(R):
        cx = (x + 0.5) / w * 2 - 1
        cy = (y + 0.5) / h * 2 - 1
        c = mix(hexc("2F8A45"), hexc("144A26"), (cy + 1) / 2 * 0.8 + rng.uniform(-0.08, 0.08))
        if abs(cy) < 0.2:
            c = hexc("7CC487")
        elif abs(cy - cx * 0.6) < 0.12 or abs(cy + cx * 0.6) < 0.12:
            c = mix(c, hexc("5FAE6C"), 0.5)
        if x in (0, w - 1) or y in (0, h - 1):
            c = hexc("0E3A1C") if (x + y) % 2 else hexc("3E9C54")
        if (x, y) in ((2, 1), (3, 1), (2, 2)):
            c = hexc("BFF0C4")
        cv.set(X, Y, c)


def p_bell(cv, R, rng):
    x0, y0, w, h = R
    p_sphere(cv, R, rng, hexc("E8B436"), hexc("FFFBE0"), metallic=True)
    for x in range(1, w - 1):
        cv.set(x0 + x, y0 + h - 3, hexc("5A3A08"))
    cv.set(x0 + w // 2, y0 + h - 2, hexc("2A1A04"))
    cv.set(x0 + w // 2 - 1, y0 + h - 2, hexc("2A1A04"))


def p_filler(cv, rng):
    for y in range(cv.h):
        for x in range(cv.w):
            if cv.px[y][x][3] == 0:
                cv.set(x, y, mix(hexc("2A190D"), hexc("3A2414"), rng.random()))


PINE = dict(base=hexc("2C6B3A"), light=hexc("4E9A52"), dark=hexc("1B4A28"), hi=hexc("8CCB7A"), deep=hexc("0E2A17"))
PINE_DARK = dict(base=hexc("1F5A3A"), light=hexc("3C8458"), dark=hexc("123D26"), hi=hexc("6FB48A"), deep=hexc("082016"))
PINE_LIGHT = dict(base=hexc("3E8446"), light=hexc("6DB863"), dark=hexc("27602F"), hi=hexc("B2E28E"), deep=hexc("163C1E"))

# name -> (x, y, w, h, painter) in texture pixels
ATLAS = {
    "stile": (0, 0, 8, 32, lambda c, R, r: p_walnut(c, R, r, vertical=True, knot=True)),
    "rail": (8, 0, 24, 8, lambda c, R, r: p_walnut(c, R, r, vertical=False, tone=0.9)),
    "planks": (8, 8, 16, 16, lambda c, R, r: p_planks(c, R, r, True)),
    "panel_raised": (24, 8, 8, 16, p_raised_panel),
    "panel_flat": (8, 24, 24, 8, lambda c, R, r: p_walnut(c, R, r, vertical=False, tone=0.78)),
    "trim_h": (32, 0, 16, 4, lambda c, R, r: p_molding(c, R, r, vertical=False)),
    "iron": (32, 4, 16, 4, p_forged_iron),
    "snow": (32, 8, 16, 8, p_snow),
    "trim_v": (48, 0, 4, 16, lambda c, R, r: p_molding(c, R, r, vertical=True)),
    "rivet": (52, 0, 4, 4, lambda c, R, r: p_sphere(c, R, r, hexc("4A4C54"), hexc("C8CCD6"), metallic=True)),
    "brass": (52, 4, 4, 4, p_brass),
    "twinkle": (52, 8, 4, 4, lambda c, R, r: p_glow(c, R, r, hexc("FFFBEA"), hexc("FFC04A"))),
    "berry": (52, 12, 4, 4, lambda c, R, r: p_sphere(c, R, r, hexc("E0182C"))),
    "brass_plate": (56, 0, 8, 16, p_brass_plate),
    "pine": (32, 16, 16, 8, lambda c, R, r: p_pine(c, R, r, **PINE)),
    "pine_dark": (48, 16, 16, 8, lambda c, R, r: p_pine(c, R, r, **PINE_DARK)),
    "pine_light": (32, 24, 16, 8, lambda c, R, r: p_pine(c, R, r, **PINE_LIGHT)),
    "velvet": (48, 24, 8, 8, p_velvet),
    "bell": (56, 24, 8, 8, p_bell),
    "planks_back": (0, 32, 16, 16, lambda c, R, r: p_planks(c, R, r, False)),
    "velvet_tail": (16, 32, 8, 16, p_velvet_tail),
    "holly": (24, 32, 8, 8, p_holly),
    "gold": (32, 32, 16, 4, p_gold),
    "kick": (48, 32, 16, 4, lambda c, R, r: p_walnut(c, R, r, vertical=False, tone=0.92, frost=True)),
}


# --------------------------------------------------------------------------------------
# Model builder
# --------------------------------------------------------------------------------------


class Model:
    def __init__(self, mid, atlas, seed):
        self.id = mid
        self.atlas = atlas
        self.rng = random.Random(seed)
        self.elements = []

    def cube(self, name, frm, to, mat, mode="tile", frac=None, rot=None, emit=0, shade_on=True,
             faces=None, ppu=1.0):
        frm = [round(v, 4) for v in frm]
        to = [round(v, 4) for v in to]
        el = {"name": name, "from": frm, "to": to}
        if rot is not None:
            axis, angle, origin = rot
            el["rotation"] = {"angle": float(angle), "axis": axis, "origin": [round(v, 4) for v in origin]}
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
            fj[f] = {"uv": self.uv(m, md, fr, dims[f], ppu), "texture": "#tex"}
        el["faces"] = fj
        self.elements.append(el)
        return el

    def uv(self, mat, mode, frac, dims, ppu):
        rx, ry, rw, rh = self.atlas[mat][:4]
        if mode == "fit":
            fx0, fy0, fx1, fy1 = frac or (0.0, 0.0, 1.0, 1.0)
            u0, v0, u1, v1 = rx + rw * fx0, ry + rh * fy0, rx + rw * fx1, ry + rh * fy1
        else:
            pw = max(0.5, min(dims[0] * ppu, rw))
            ph = max(0.5, min(dims[1] * ppu, rh))
            ox = self.rng.randint(0, int(math.floor(rw - pw)))
            oy = self.rng.randint(0, int(math.floor(rh - ph)))
            u0, v0, u1, v1 = rx + ox, ry + oy, rx + ox + pw, ry + oy + ph
        s = 16.0 / TEX
        return [round(u0 * s, 4), round(v0 * s, 4), round(u1 * s, 4), round(v1 * s, 4)]

    def paint(self):
        cv = Canvas()
        rng = random.Random(SEED * 31 + 7)
        for name in sorted(self.atlas, key=lambda n: (self.atlas[n][1], self.atlas[n][0])):
            x, y, w, h, painter = self.atlas[name]
            painter(cv, (x, y, w, h), rng)
        p_filler(cv, rng)
        return cv


def box_c(cx, cy, cz, sx, sy, sz):
    return ([cx - sx / 2.0, cy - sy / 2.0, cz - sz / 2.0], [cx + sx / 2.0, cy + sy / 2.0, cz + sz / 2.0])


def line_box(cx, cy, z0, z1, length, thick, line_angle):
    """Box in the XY plane whose long axis follows `line_angle` (multiple of 22.5 deg)."""
    a = ((line_angle + 90.0) % 180.0) - 90.0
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
# WREATH DOOR   front = north (-Z), slab z 13..16, frame front plane z = 13
# --------------------------------------------------------------------------------------

ZF, ZB = 13.0, 16.0          # door slab front / back planes
PF, PB = 13.75, 15.25        # recessed panel faces (0.75 inset on both sides)
WX, WY = 8.0, 22.5           # wreath centre


def build():
    m = Model(MODEL_ID, ATLAS, SEED)
    wood_ends = {"up": ("rail",), "down": ("rail",)}

    # ---------------- Frame: stiles + rails (full slab thickness) ----------------
    m.cube("stile_left", [0, 0, ZF], [3, 32, ZB], "stile", faces=wood_ends)
    m.cube("stile_right", [13, 0, ZF], [16, 32, ZB], "stile", faces=wood_ends)
    m.cube("rail_bottom_kick", [3, 0, ZF], [13, 4.5, ZB], "rail")
    m.cube("rail_lock", [3, 13.5, ZF], [13, 17, ZB], "rail")
    m.cube("rail_top", [3, 29, ZF], [13, 32, ZB], "rail")
    m.cube("muntin_lower", [7.25, 4.5, ZF], [8.75, 13.5, ZB], "stile", faces=wood_ends)

    # ---------------- Lower recessed panels with raised, bevelled fields ----------------
    for side, (x0, x1) in (("left", (3, 7.25)), ("right", (8.75, 13))):
        m.cube("panel_lower_%s" % side, [x0, 4.5, PF], [x1, 13.5, PB], "panel_flat")
        m.cube("panel_lower_%s_raised" % side, [x0 + 0.75, 5.25, PF - 0.3], [x1 - 0.75, 12.75, PB + 0.3],
               "panel_raised", "fit", faces={"east": ("trim_v",), "west": ("trim_v",),
                                             "up": ("trim_h",), "down": ("trim_h",)})

    # ---------------- Upper arched planked panel (wreath backdrop) ----------------
    m.cube("panel_upper_planks", [3, 17, PF], [13, 29, PB], "planks", "fit",
           faces={"south": ("planks_back", "fit"), "east": ("panel_flat",), "west": ("panel_flat",),
                  "up": ("panel_flat",), "down": ("panel_flat",)})
    # arch spandrels: 45-degree squares centred on the opening's top corners (hidden half sits in the frame)
    sp = 3.54
    for side, cx in (("left", 3.0), ("right", 13.0)):
        f, t = box_c(cx, 29.0, (ZF + ZB) / 2.0, sp, sp, (ZB - ZF) - 0.1)
        m.cube("arch_spandrel_%s" % side, f, t, "rail", rot=("z", 45.0, [cx, 29.0, (ZF + ZB) / 2.0]))

    # bevelled molding framing the upper opening (sits in the recess, proud of the planks)
    mz0, mz1 = ZF + 0.3, PF
    m.cube("molding_upper_left", [3, 17, mz0], [3.4, 26.5, mz1], "trim_v", ppu=2.0)
    m.cube("molding_upper_right", [12.6, 17, mz0], [13, 26.5, mz1], "trim_v", ppu=2.0)
    m.cube("molding_upper_bottom", [3, 17, mz0], [13, 17.4, mz1], "trim_h", ppu=2.0)
    m.cube("molding_upper_top", [5.5, 28.6, mz0], [10.5, 29, mz1], "trim_h", ppu=2.0)
    for side, (cx, cy, ang) in (("left", (4.25 + 0.2, 27.75 - 0.2, 45.0)),
                                ("right", (11.75 - 0.2, 27.75 - 0.2, -45.0))):
        f, t, rot = line_box(cx, cy, mz0, mz1, 3.6, 0.4, ang)
        m.cube("molding_arch_%s" % side, f, t, "trim_h", rot=rot, ppu=2.0)

    # ---------------- Kick board + frosted snow sill ----------------
    m.cube("kick_board", [0.25, 1.0, ZF - 0.25], [15.75, 4.0, ZF], "kick", "fit",
           faces={"up": ("snow",), "east": ("rail",), "west": ("rail",), "down": ("rail",)})
    m.cube("snow_sill", [0, 0, ZF - 0.5], [16, 1.0, ZF], "snow", ppu=2.0)

    # ---------------- Forged-iron strap hinges (left edge) ----------------
    for label, hy in (("lower", 6.5), ("upper", 25.5)):
        m.cube("hinge_%s_strap" % label, [0, hy - 0.55, ZF - 0.3], [2.8, hy + 0.55, ZF], "iron", ppu=2.0)
        f, t = box_c(3.0, hy, ZF - 0.15, 0.9, 0.9, 0.3)
        m.cube("hinge_%s_tip" % label, f, t, "iron", rot=("z", 45.0, [3.0, hy, ZF - 0.15]), ppu=2.0)
        m.cube("hinge_%s_knuckle" % label, [0, hy - 1.6, ZF - 0.65], [0.9, hy + 1.6, ZF], "iron",
               faces={"up": ("rivet", "fit"), "down": ("rivet", "fit")}, ppu=2.0)
        for j, rx in enumerate((1.55, 2.45)):
            f, t = box_c(rx, hy, ZF - 0.425, 0.4, 0.4, 0.25)
            m.cube("hinge_%s_rivet_%d" % (label, j), f, t, "rivet", "fit")

    # ---------------- Brass lever handle + keyhole escutcheon (front and back) ----------------
    for label, sgn, zp in (("front", -1, ZF), ("back", 1, ZB)):
        def zr(a, b):  # depth range measured outward from the door face
            lo, hi = zp + sgn * a, zp + sgn * b
            return min(lo, hi), max(lo, hi)
        z0, z1 = zr(0.0, 0.25)
        m.cube("handle_%s_escutcheon" % label, [12.8, 13.6, z0], [14.2, 17.4, z1], "brass_plate", "fit",
               faces={k: ("brass",) for k in ("east", "west", "up", "down")}, ppu=2.0)
        z0, z1 = zr(0.25, 0.55)
        m.cube("handle_%s_rose" % label, [13.1, 15.6, z0], [13.9, 16.4, z1], "brass", "fit")
        z0, z1 = zr(0.3, 0.8)
        m.cube("handle_%s_lever" % label, [12.0, 15.75, z0], [13.8, 16.25, z1], "brass", ppu=2.0)
        m.cube("handle_%s_lever_tip" % label, [12.0, 15.35, z0], [12.5, 16.25, z1], "brass", "fit")

    # ---------------- Brass nail + red hanging ribbon ----------------
    m.cube("ribbon_nail", [7.65, 29.15, ZF - 0.55], [8.35, 29.85, ZF], "brass", "fit")
    for side, (dx, ang) in (("left", (-0.57, 112.5)), ("right", (0.57, 67.5))):
        f, t, rot = line_box(WX + dx, 28.1, ZF - 0.4, ZF - 0.1, 3.3, 0.35, ang)
        m.cube("ribbon_hanger_%s" % side, f, t, "velvet", rot=rot, ppu=2.0)

    # ---------------- Evergreen wreath ----------------
    def ring_pt(theta, r):
        a = math.radians(theta)
        return WX + r * math.cos(a), WY + r * math.sin(a)

    # main ring: 8 tangent boughs, alternating depth, back resting near the recessed planks
    for k in range(8):
        th = 45.0 * k
        cx, cy = ring_pt(th, 3.35)
        z0 = 12.1 if k % 2 == 0 else 12.4
        f, t, rot = line_box(cx, cy, z0, 13.6, 3.1, 2.0, th + 90.0)
        m.cube("wreath_ring_%03d" % int(th), f, t, "pine" if k % 2 == 0 else "pine_dark", rot=rot, ppu=2.0)
    # fluffy front layer offset 22.5 deg -> plush round silhouette
    for k in range(8):
        th = 22.5 + 45.0 * k
        cx, cy = ring_pt(th, 3.25)
        z0 = 11.4 if k % 2 == 0 else 11.7
        f, t, rot = line_box(cx, cy, z0, 12.7, 2.6, 1.6, th + 90.0)
        m.cube("wreath_front_%05.1f" % th, f, t, "pine_light" if k % 2 == 0 else "pine", rot=rot, ppu=2.0)
    # radial needle tufts breaking the outline
    for th in (0.0, 112.5, 157.5, 337.5):
        cx, cy = ring_pt(th, 4.45)
        f, t, rot = line_box(cx, cy, 12.3, 13.3, 1.4, 1.2, th)
        m.cube("wreath_tuft_%05.1f" % th, f, t, "pine_dark" if th % 45 else "pine_light", rot=rot, ppu=2.0)

    # holly sprigs: two glossy leaves + two berries each (top one hides the ribbon junction)
    for i, th in enumerate((90.0, 32.0, 148.0)):
        cx, cy = ring_pt(th, 3.4)
        for side, (ox, ang) in enumerate(((-0.7, -22.5), (0.7, 22.5))):
            f, t, rot = line_box(cx + ox, cy + 0.2, 11.0, 11.35, 1.7, 0.75, ang)
            m.cube("holly_%d_leaf_%d" % (i, side), f, t, "holly", "fit", rot=rot)
        for j, (bx, by) in enumerate(((-0.3, -0.25), (0.3, -0.1))):
            f, t = box_c(cx + bx, cy + by, 10.95, 0.6, 0.6, 0.6)
            m.cube("holly_%d_berry_%d" % (i, j), f, t, "berry", "fit")

    # miniature gold jingle bells (body + flared lip)
    for i, th in enumerate((200.0, 340.0)):
        cx, cy = ring_pt(th, 3.6)
        m.cube("bell_%d" % i, [cx - 0.45, cy - 0.35, 10.9], [cx + 0.45, cy + 0.6, 11.75], "bell", "fit")
        m.cube("bell_%d_lip" % i, [cx - 0.6, cy - 0.6, 10.8], [cx + 0.6, cy - 0.3, 11.85], "gold", "fit")

    # warm fairy lights tucked into the boughs
    for i, (th, r) in enumerate(((0.0, 2.55), (60.0, 4.1), (120.0, 4.1), (180.0, 2.55), (232.0, 4.2), (308.0, 4.2))):
        cx, cy = ring_pt(th, r)
        f, t = box_c(cx, cy, 11.25, 0.5, 0.5, 0.5)
        m.cube("fairy_light_%d" % i, f, t, "twinkle", "fit", emit=12, shade_on=False)

    # crimson velvet bow at the bottom: knot, plump loops, gold-trimmed swallow-tails
    by = WY - 3.5
    m.cube("bow_knot", [WX - 0.6, by - 0.6, 10.5], [WX + 0.6, by + 0.6, 11.7], "velvet", "fit")
    for side, (dx, ang) in (("left", (-1.35, 157.5)), ("right", (1.35, 22.5))):
        f, t, rot = line_box(WX + dx, by + 0.35, 10.8, 11.9, 2.4, 1.5, ang)
        m.cube("bow_loop_%s" % side, f, t, "velvet", "fit", rot=rot)
    for side, (dx, ang) in (("left", (-0.55, 247.5)), ("right", (0.55, 292.5))):
        f, t, rot = line_box(WX + dx, by - 1.45, 10.9, 11.4, 2.4, 0.9, ang)
        m.cube("bow_tail_%s" % side, f, t, "velvet_tail", "fit", rot=rot)

    display = {
        "gui": {"rotation": [12, 200, 0], "translation": [1.0, -3.5, 0], "scale": [0.45, 0.45, 0.45]},
        "ground": {"rotation": [0, 0, 0], "translation": [0, 1.5, 0], "scale": [0.22, 0.22, 0.22]},
        "fixed": dict(FIXED_DISPLAY),
        "thirdperson_righthand": {"rotation": [75, 200, 0], "translation": [0, -1.5, -1.5], "scale": [0.24, 0.24, 0.24]},
        "thirdperson_lefthand": {"rotation": [75, 160, 0], "translation": [0, -1.5, -1.5], "scale": [0.24, 0.24, 0.24]},
        "firstperson_righthand": {"rotation": [0, 170, 0], "translation": [1.5, -2.5, -1], "scale": [0.3, 0.3, 0.3]},
        "firstperson_lefthand": {"rotation": [0, 190, 0], "translation": [1.5, -2.5, -1], "scale": [0.3, 0.3, 0.3]},
        "head": {"rotation": [0, 180, 0], "translation": [0, 4, 0], "scale": [0.5, 0.5, 0.5]},
    }
    return m, display


# --------------------------------------------------------------------------------------
# Output + strict validation
# --------------------------------------------------------------------------------------


def write(model, display):
    cv = model.paint()
    model_json = {
        "credit": "BlimpCustoms - generated by tools/gen_model_door.py",
        "texture_size": [TEX, TEX],
        "textures": {"tex": "%s:item/%s" % (NAMESPACE, model.id), "particle": "%s:item/%s" % (NAMESPACE, model.id)},
        "elements": model.elements,
        "display": display,
    }
    item_json = {"model": {"type": "minecraft:model", "model": "%s:item/%s" % (NAMESPACE, model.id)}}
    paths = {
        "item": os.path.join(NS_DIR, "items", model.id + ".json"),
        "model": os.path.join(NS_DIR, "models", "item", model.id + ".json"),
        "texture": os.path.join(NS_DIR, "textures", "item", model.id + ".png"),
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
        fh.write(cv.png_bytes())
    return paths


def check_atlas():
    errs = []
    rects = [(n, v[:4]) for n, v in ATLAS.items()]
    for i, (na, (ax, ay, aw, ah)) in enumerate(rects):
        if ax < 0 or ay < 0 or ax + aw > TEX or ay + ah > TEX:
            errs.append("atlas region %s outside texture" % na)
        for nb, (bx, by, bw, bh) in rects[i + 1:]:
            if ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah:
                errs.append("atlas regions overlap: %s / %s" % (na, nb))
    return errs


def validate(paths):
    errs = check_atlas()
    with open(paths["item"], encoding="utf-8") as fh:
        item = json.load(fh)
    if item != {"model": {"type": "minecraft:model", "model": "%s:item/%s" % (NAMESPACE, MODEL_ID)}}:
        errs.append("item definition mismatch")
    with open(paths["model"], encoding="utf-8") as fh:
        model = json.load(fh)
    with open(paths["texture"], "rb") as fh:
        data = fh.read()
    rows = None
    try:
        w, h, rows = decode_png_rgba(data)
        if (w, h) != (TEX, TEX):
            errs.append("texture size %dx%d" % (w, h))
        elif any(p[3] != 255 for row in rows for p in row):
            errs.append("texture has non-opaque pixels")
    except Exception as exc:  # noqa: BLE001
        errs.append("png: %s" % exc)
    if model.get("texture_size") != [TEX, TEX]:
        errs.append("texture_size")
    want = "%s:item/%s" % (NAMESPACE, MODEL_ID)
    if model.get("textures") != {"tex": want, "particle": want}:
        errs.append("textures block %r" % model.get("textures"))
    disp = model.get("display", {})
    for k in ("gui", "ground", "fixed", "thirdperson_righthand", "firstperson_righthand", "head"):
        d = disp.get(k)
        if not d or set(d) != {"rotation", "translation", "scale"}:
            errs.append("missing/incomplete display." + k)
            continue
        if any(abs(v) > 80 for v in d["translation"]) or any(not (0 < v <= 4) for v in d["scale"]):
            errs.append("display.%s out of range" % k)
    if disp.get("fixed") != FIXED_DISPLAY:
        errs.append("display.fixed must be exactly %r, got %r" % (FIXED_DISPLAY, disp.get("fixed")))

    els = model["elements"]
    if not (CUBE_RANGE[0] <= len(els) <= CUBE_RANGE[1]):
        errs.append("cube count %d outside %r" % (len(els), CUBE_RANGE))
    names = [el.get("name") for el in els]
    if len(set(names)) != len(names):
        errs.append("duplicate element names")
    lo, hi = [1e9] * 3, [-1e9] * 3
    glowing = 0
    for i, el in enumerate(els):
        tag = "#%d(%s)" % (i, el.get("name"))
        f, t = el["from"], el["to"]
        for a in range(3):
            if not (-16 <= f[a] <= 32 and -16 <= t[a] <= 32):
                errs.append("%s coord out of [-16,32]" % tag)
            if not (f[a] < t[a]):
                errs.append("%s from >= to on axis %d" % (tag, a))
            if t[a] - f[a] < 0.25 - 1e-9:
                errs.append("%s axis %d thickness %.3f < 0.25" % (tag, a, t[a] - f[a]))
            lo[a], hi[a] = min(lo[a], f[a]), max(hi[a], t[a])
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
            glowing += 1
            if not (le == 12 and el.get("shade") is False):
                errs.append("%s glow cubes must be shade:false + light_emission 12" % tag)
        faces = el.get("faces", {})
        if set(faces) != set(FACES):
            errs.append("%s faces %r" % (tag, sorted(faces)))
        for fn, fc in faces.items():
            uv = fc.get("uv")
            if fc.get("texture") != "#tex":
                errs.append("%s/%s texture ref" % (tag, fn))
            if not uv or len(uv) != 4 or any(not (0.0 <= v <= 16.0) for v in uv) or not (uv[0] < uv[2] and uv[1] < uv[3]):
                errs.append("%s/%s bad uv %r" % (tag, fn, uv))
    # footprint: exact door slab and sensible decoration envelope
    door = [el for el in els if el["name"] in ("stile_left", "stile_right")]
    if len(door) != 2 or any(el["from"][1] != 0 or el["to"][1] != 32 or el["from"][2] != ZF or el["to"][2] != ZB
                             for el in door):
        errs.append("door stiles must span y 0..32, z 13..16")
    if lo[0] != 0 or hi[0] != 16 or lo[1] != 0 or hi[1] != 32:
        errs.append("bbox x/y must be exactly 0..16 x 0..32, got x %.2f..%.2f y %.2f..%.2f" % (lo[0], hi[0], lo[1], hi[1]))
    if lo[2] < 10.0 or hi[2] > 16.8 + 1e-9:
        errs.append("bbox z %.2f..%.2f outside decoration envelope 10..16.8" % (lo[2], hi[2]))
    return errs, len(els), glowing, lo, hi, len(data)


def main():
    model, display = build()
    paths = write(model, display)
    errs, n, glowing, lo, hi, nbytes = validate(paths)
    print("BlimpCustoms wreath_door (gen_model_door.py)")
    print("  [%s] %s  %d cubes (%d glowing) | bbox x[%.2f..%.2f] y[%.2f..%.2f] z[%.2f..%.2f] | png %d B"
          % ("OK " if not errs else "ERR", MODEL_ID, n, glowing, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], nbytes))
    for k in ("item", "model", "texture"):
        print("        %-7s %s" % (k, os.path.relpath(paths[k], ROOT)))
    for e in errs[:60]:
        print("        ERROR:", e)
    if errs:
        print("VALIDATION FAILED")
        sys.exit(1)
    print("wreath_door passed validation.")


if __name__ == "__main__":
    main()
