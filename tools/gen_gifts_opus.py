#!/usr/bin/env python3
"""
BlimpCustoms - premium gift variants generator.

    gift_purple  Sugarplum Velvet & Rose-Gold Gift
    gift_kraft   Nordic Kraft & Pine Parcel
    gift_stack   Double-Stacked Holiday Gifts
    gift_trio    Festive Mini-Gift Cluster

Pure Python 3 stdlib (json/math/random/struct/zlib), fixed seed. For every <id> it writes:
    resourcepack/assets/blimpcustoms/items/<id>.json          (26.x item definition)
    resourcepack/assets/blimpcustoms/models/item/<id>.json    (Blockbench-style element model)
    resourcepack/assets/blimpcustoms/textures/item/<id>.png   (64x64 RGBA pixel-art atlas)

Texture pipeline
    Each model declares named materials (size + painter). A shelf packer places them on the
    64x64 atlas, any unused texel is painted with a textured filler (atlas is 100% opaque).
    Cube faces are UV-mapped by material kind:
      * "tile"    - PPU texels per model unit with a random integer offset (paper, metal, cone)
      * "fit"     - the whole region stretched over the face (kraft panels, star tag)
      * ribbon    - materials registered as ribbons have _h/_v variants; the across-ribbon axis
                    is fitted (crisp edge highlights on every band) and the length axis is tiled.

Validation (run automatically, non-zero exit on failure)
    bounds [-16,32], from<to, thickness >= 0.25, angles in {-45,-22.5,0,22.5,45}, UVs in
    [0,16] with u1<u2 & v1<v2, all sampled texels opaque, display block (fixed exact), cube
    count 45..85, rotated world bounds (both handedness conventions), no coplanar same-facing
    overlapping faces between elements sharing a transform (z-fighting), gift_trio inside
    [1..15, 0..10, 1..15] with zero interpenetration between its three presents, gift_stack
    top box resting fully on the lower lid.

Run:  python3 tools/gen_gifts_opus.py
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
TEX = 64
VALID_ANGLES = (-45.0, -22.5, 0.0, 22.5, 45.0)
FACES = ("north", "south", "east", "west", "up", "down")
SEED = 20261213
EPS = 1e-6

FIXED_DISPLAY = {"rotation": [0, 180, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]}

# ======================================================================================
# Colour helpers
# ======================================================================================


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


# ======================================================================================
# Canvas + PNG writer / reader
# ======================================================================================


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
    """Minimal decoder for our own (filter-0, RGBA8, non-interlaced) PNGs."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "bad PNG signature"
    pos, idat, w, h = 8, b"", 0, 0
    while pos < len(data):
        (ln,) = struct.unpack(">I", data[pos:pos + 4])
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        (crc,) = struct.unpack(">I", data[pos + 8 + ln:pos + 12 + ln])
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
        assert raw[off] == 0, "unexpected filter"
        line = raw[off + 1:off + 1 + w * 4]
        rows.append([tuple(line[i:i + 4]) for i in range(0, w * 4, 4)])
    return w, h, rows


# ======================================================================================
# Painters - each returns paint(cv, R, rng) for region R = (x0, y0, w, h)
# ======================================================================================


def cells(R):
    x0, y0, w, h = R
    for y in range(h):
        for x in range(w):
            yield x, y, x0 + x, y0 + y


def lowfreq(x, y, k1, k2, ph):
    return (math.sin(x * k1 + ph) * 0.5 + math.sin(y * k2 + ph * 1.7) * 0.35
            + math.sin((x + y) * (k1 + k2) * 0.5 + ph * 0.3) * 0.25)


def put_star5(cv, ox, oy, core, arm, glint=None):
    """A tiny 3x3 + sparkle star centred at (ox, oy) (clipped by caller's region test)."""
    cv.set(ox, oy, core)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        cv.set(ox + dx, oy + dy, arm)
    if glint:
        cv.set(ox - 1, oy - 1, glint)


def in_region(R, x, y):
    return R[0] <= x < R[0] + R[2] and R[1] <= y < R[1] + R[3]


def p_velvet_stars(base, sheen, dark, star_core, star_arm, density=1.0, lid=False):
    def paint(cv, R, rng):
        ph = rng.uniform(0, 6.28)
        for x, y, X, Y in cells(R):
            n = lowfreq(x, y, 0.55, 0.37, ph)
            band = math.sin((x * 0.8 + y * 0.45) * 0.9 + ph) * 0.5 + 0.5  # crushed-velvet sheen
            c = mix(base, sheen, 0.10 + 0.28 * band * band)
            c = mix(c, dark, 0.18 + 0.12 * n)
            c = shade(c, 1.0 + rng.uniform(-0.07, 0.07))
            if lid and y == 0:
                c = mix(c, sheen, 0.45)
            if lid and y == R[3] - 1:
                c = mix(c, dark, 0.5)
            cv.set(X, Y, c)
        x0, y0, w, h = R
        step = 6
        for gy in range(1, h, step):
            for gx in range(1 + (gy // step % 2) * 3, w, step):
                if rng.random() > 0.85 * density:
                    continue
                sx, sy = x0 + gx + rng.randint(-1, 1), y0 + gy + rng.randint(-1, 1)
                if rng.random() < 0.45:
                    for dx, dy, col in ((0, 0, star_core), (1, 0, star_arm), (-1, 0, star_arm),
                                        (0, 1, star_arm), (0, -1, star_arm)):
                        if in_region(R, sx + dx, sy + dy):
                            cv.set(sx + dx, sy + dy, col)
                elif in_region(R, sx, sy):
                    cv.set(sx, sy, mix(star_arm, star_core, rng.random()))
    return paint


def p_metal(base, hi, lo, sparkle=None, diag=True):
    def paint(cv, R, rng):
        ph = rng.uniform(0, 6.28)
        for x, y, X, Y in cells(R):
            t = (x + y * 0.7) if diag else y
            s = math.sin(t * 0.55 + ph) * 0.5 + 0.5
            c = mix(lo, base, 0.55 + 0.45 * s)
            if s > 0.92:
                c = mix(c, hi, 0.75)
            c = shade(c, 1.0 + rng.uniform(-0.05, 0.05))
            cv.set(X, Y, c)
            if sparkle and rng.random() < 0.035:
                cv.set(X, Y, sparkle)
    return paint


def p_ribbon(base, hi, lo, horizontal, metallic=False, stitch=None, pattern=None):
    """Ribbon strip. `horizontal`: length runs along x (u); across-width runs along y."""
    def paint(cv, R, rng):
        x0, y0, w, h = R
        n_across = h if horizontal else w
        ph = rng.uniform(0, 6.28)
        for x, y, X, Y in cells(R):
            a, l = (y, x) if horizontal else (x, y)
            t = a / max(1, n_across - 1)
            prof = 1.0 - abs(t - 0.5) * 2.0          # 0 at edges, 1 in middle
            c = mix(lo, base, min(1.0, prof * 2.2))
            if metallic:
                glint = math.sin(l * 0.45 + ph) * 0.5 + 0.5
                if glint > 0.82 and 0.2 < t < 0.8:
                    c = mix(c, hi, 0.65)
            else:
                wave = math.sin(l * 0.32 + ph) * 0.5 + 0.5
                c = mix(c, hi, 0.18 * wave)
            if abs(t - 0.38) < 0.75 / max(1, n_across):
                c = mix(c, hi, 0.55)  # centre sheen line
            if a == 0 or a == n_across - 1:
                c = mix(c, lo, 0.55)
                if stitch and l % 3 == 0:
                    c = stitch
            if pattern:
                pc = pattern(a, l, n_across, rng)
                if pc is not None:
                    c = pc
            c = shade(c, 1.0 + rng.uniform(-0.05, 0.05))
            cv.set(X, Y, c)
            if metallic and rng.random() < 0.03 and 0 < a < n_across - 1:
                cv.set(X, Y, mix(hi, (255, 255, 255), 0.5))
    return paint


def p_knot(base, hi, lo):
    def paint(cv, R, rng):
        x0, y0, w, h = R
        for x, y, X, Y in cells(R):
            wav = math.sin(y * 1.6 + math.sin(x * 0.9) * 1.2)
            c = mix(lo, base, 0.6 + 0.4 * wav)
            if wav > 0.85:
                c = mix(c, hi, 0.6)
            if x == 0 or x == w - 1:
                c = mix(c, lo, 0.45)
            c = shade(c, 1.0 + rng.uniform(-0.05, 0.05))
            cv.set(X, Y, c)
    return paint


def p_star_tag(gold, hi, lo):
    def paint(cv, R, rng):
        x0, y0, w, h = R
        cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
        for x, y, X, Y in cells(R):
            d = max(abs(x - cx), abs(y - cy)) / max(cx, 1)
            c = mix(hi, gold, d * 1.1)
            if x == 0 or y == h - 1:
                c = mix(c, lo, 0.6)
            if x == w - 1 or y == 0:
                c = mix(c, hi, 0.4)
            c = shade(c, 1.0 + rng.uniform(-0.04, 0.04))
            cv.set(X, Y, c)
        cv.set(x0 + int(cx), y0 + int(cy), (255, 250, 220, 255))
    return paint


def p_stripes(base, stripe, stripe_hi, pin, period=7, width=2, dark=None):
    """Vertical stripes (along v) - wrapping paper (navy/silver, emerald/silver ...)."""
    def paint(cv, R, rng):
        ph = rng.uniform(0, 6.28)
        for x, y, X, Y in cells(R):
            k = x % period
            n = lowfreq(x, y, 0.4, 0.3, ph)
            c = shade(base, 1.0 + 0.06 * n + rng.uniform(-0.05, 0.05))
            if k < width:
                c = mix(stripe, stripe_hi, 0.5 + 0.5 * math.sin(y * 0.5 + ph + x))
                if k == 0:
                    c = mix(c, stripe_hi, 0.35)
                c = shade(c, 1.0 + rng.uniform(-0.04, 0.04))
            elif k == width + (period - width) // 2 and pin is not None:
                c = mix(c, pin, 0.65)
            elif dark is not None and k == width:
                c = mix(c, dark, 0.5)
            cv.set(X, Y, c)
    return paint


def p_polka(base, dark, dot, dot_hi, dot_lo, spacing=5):
    def paint(cv, R, rng):
        x0, y0, w, h = R
        ph = rng.uniform(0, 6.28)
        for x, y, X, Y in cells(R):
            n = lowfreq(x, y, 0.45, 0.35, ph)
            c = mix(base, dark, 0.15 + 0.12 * n)
            cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.05, 0.05)))
        for gy in range(1, h + spacing, spacing):
            off = 2 if (gy // spacing) % 2 else 0
            for gx in range(off, w + spacing, spacing):
                for dx, dy, col in ((0, 0, dot_hi), (1, 0, dot), (0, 1, dot), (1, 1, dot_lo)):
                    X, Y = x0 + gx + dx, y0 + gy + dy
                    if in_region(R, X, Y):
                        cv.set(X, Y, shade(col, 1.0 + rng.uniform(-0.04, 0.04)))
    return paint


def p_lattice(base, dark, line, line_hi, spacing=6):
    """Diagonal diamond lattice with jewel dots at the crossings (crimson & gold)."""
    def paint(cv, R, rng):
        ph = rng.uniform(0, 6.28)
        for x, y, X, Y in cells(R):
            n = lowfreq(x, y, 0.5, 0.4, ph)
            c = mix(base, dark, 0.15 + 0.12 * n)
            a, b = (x + y) % spacing, (x - y) % spacing
            if a == 0 or b == 0:
                c = mix(line, line_hi, 0.5 + 0.5 * math.sin((x - y) * 0.7))
            if a == 0 and b == 0:
                c = line_hi
            cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.05, 0.05)))
    return paint


def p_snowflake_paper(base, dark, flake, flake_dim, spacing=7):
    """Emerald paper with tiny silver snowflakes + pinstripes."""
    def paint(cv, R, rng):
        x0, y0, w, h = R
        ph = rng.uniform(0, 6.28)
        for x, y, X, Y in cells(R):
            n = lowfreq(x, y, 0.45, 0.35, ph)
            c = mix(base, dark, 0.12 + 0.14 * n)
            if x % spacing == spacing - 1 and y % 2 == 0:
                c = mix(c, flake_dim, 0.3)
            cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.05, 0.05)))
        for gy in range(2, h + spacing, spacing):
            off = 3 if (gy // spacing) % 2 else 0
            for gx in range(off + 1, w + spacing, spacing):
                pts = [(0, 0, flake), (1, 0, flake_dim), (-1, 0, flake_dim), (0, 1, flake_dim), (0, -1, flake_dim)]
                for dx, dy, col in pts:
                    X, Y = x0 + gx + dx, y0 + gy + dy
                    if in_region(R, X, Y):
                        cv.set(X, Y, col)
    return paint


def p_argyle(base, dark, band, band_hi, period=6):
    """Warm gold paper with icy-blue horizontal bands and pale cross-hatch."""
    def paint(cv, R, rng):
        ph = rng.uniform(0, 6.28)
        for x, y, X, Y in cells(R):
            n = lowfreq(x, y, 0.5, 0.33, ph)
            c = mix(base, dark, 0.12 + 0.12 * n)
            k = y % period
            if k in (0, 1):
                c = mix(band, band_hi, 0.35 if k == 0 else 0.0)
                c = shade(c, 1.0 + 0.05 * math.sin(x * 0.8 + ph))
            elif k == 3 and (x + y // period) % 3 == 0:
                c = mix(c, band_hi, 0.7)
            elif (x * 2 + y) % 9 == 0:
                c = mix(c, (255, 244, 200), 0.25)
            cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.04, 0.04)))
    return paint


KRAFT = hexc("B5845A")
KRAFT_DK = hexc("85593A")
KRAFT_LT = hexc("D2A57A")
SNOW = hexc("F4F1E8")
SNOW_DIM = hexc("D9D2C2")


def kraft_px(x, y, rng, ph):
    n = lowfreq(x, y, 0.33, 0.21, ph)
    c = mix(KRAFT, KRAFT_DK, 0.15 + 0.12 * n)
    r = rng.random()
    if r < 0.06:
        c = mix(c, KRAFT_LT, 0.6)  # fibre
    elif r < 0.1:
        c = mix(c, KRAFT_DK, 0.45)
    return shade(c, 1.0 + rng.uniform(-0.04, 0.04))


def p_kraft(cv, R, rng):
    ph = rng.uniform(0, 6.28)
    x0, y0, w, h = R
    for x, y, X, Y in cells(R):
        cv.set(X, Y, kraft_px(x, y, rng, ph))
    for _ in range(w * h // 28):  # horizontal fibre streaks
        sx, sy, ln = rng.randrange(w), rng.randrange(h), rng.randint(2, 4)
        col = mix(KRAFT_LT, KRAFT, rng.random() * 0.4)
        for i in range(ln):
            if sx + i < w:
                cv.set(x0 + sx + i, y0 + sy, col)


def stitch_row(cv, X0, Y, w, rng, phase=0):
    for x in range(w):
        if (x + phase) % 3 != 2:
            cv.set(X0 + x, Y, mix(SNOW, SNOW_DIM, rng.random() * 0.35))


def fairisle_band(cv, X0, Y, w, rng):
    """Nordic fair-isle band (5 rows from Y): stitch line, diamond row with red hearts, stitch line."""
    stitch_row(cv, X0, Y, w, rng)
    diamond = ("..#..", ".#.#.", "#.r.#", ".#.#.", "..#..")
    for x in range(w):
        k = x % 6
        for j in range(3):
            row = diamond[j + 1]
            ch = row[k] if k < 5 else "."
            if ch == "#":
                cv.set(X0 + x, Y + 1 + j, SNOW)
            elif ch == "r":
                cv.set(X0 + x, Y + 1 + j, hexc("C23B33"))
    stitch_row(cv, X0, Y + 4, w, rng, 1)


SNOWFLAKE_7 = [
    "...#...",
    ".#.#.#.",
    "..###..",
    "###.###",
    "..###..",
    ".#.#.#.",
    "...#...",
]


def p_kraft_panel(border=True, flakes=((0.25, 0.5),), frame=False):
    def paint(cv, R, rng):
        p_kraft(cv, R, rng)
        x0, y0, w, h = R
        if border:
            stitch_row(cv, x0, y0 + 1, w, rng)
            fairisle_band(cv, x0, y0 + h - 6, w, rng)
        if frame:  # stitched running border all round (top of the parcel)
            stitch_row(cv, x0, y0 + 1, w, rng)
            stitch_row(cv, x0, y0 + h - 2, w, rng, 1)
            for y in range(2, h - 2):
                if y % 3 != 2:
                    cv.set(x0 + 1, y0 + y, SNOW)
                    cv.set(x0 + w - 2, y0 + y, SNOW)
        for fx, fy in flakes:
            cx = x0 + int(round(fx * (w - 1))) - 3
            cy = y0 + int(round(fy * (h - 1))) - 3
            for j, row in enumerate(SNOWFLAKE_7):
                for i, ch in enumerate(row):
                    if ch == "#":
                        cv.set(cx + i, cy + j, SNOW if (i == 3 or j == 3) else SNOW_DIM)
    return paint


def p_pinecone(cv, R, rng):
    base, dark, light = hexc("7A4A26"), hexc("3E2410"), hexc("B07A44")
    x0, y0, w, h = R
    for x, y, X, Y in cells(R):
        row = y // 2
        sx = (x + (row % 2) * 2) % 4
        c = base
        if y % 2 == 1:
            c = dark if sx != 0 else mix(base, dark, 0.5)  # scale underside shadow
        elif sx == 1:
            c = light  # scale tip highlight
        elif sx == 3:
            c = mix(base, dark, 0.35)
        cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.07, 0.07)))


def p_needles(cv, R, rng):
    base, dark, light = hexc("2E5A2C"), hexc("173419"), hexc("5C8F48")
    for x, y, X, Y in cells(R):
        k = (x + y * 2) % 5
        c = dark if k == 0 else light if k == 2 else base
        if (x - y) % 7 == 0:
            c = mix(c, light, 0.5)
        cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.08, 0.08)))


def p_twine(horizontal):
    cream, white, tan = hexc("EFE4CC"), hexc("FFFCF4"), hexc("BFA982")

    def paint(cv, R, rng):
        for x, y, X, Y in cells(R):
            a, l = (y, x) if horizontal else (x, y)
            k = (l + a) % 3
            c = white if k == 0 else cream if k == 1 else tan
            cv.set(X, Y, shade(c, 1.0 + rng.uniform(-0.05, 0.05)))
    return paint


def p_label(cv, R, rng):
    paper, ink, red = hexc("F3EAD6"), hexc("6B5A48"), hexc("B23A30")
    x0, y0, w, h = R
    for x, y, X, Y in cells(R):
        c = shade(paper, 1.0 + rng.uniform(-0.04, 0.04))
        if x in (0, w - 1) or y in (0, h - 1):
            c = mix(paper, ink, 0.35)
        elif y in (h // 2, h // 2 + 2) and 1 < x < w - 2 and rng.random() < 0.8:
            c = mix(paper, ink, 0.7)   # handwritten line
        cv.set(X, Y, c)
    # red wax stamp heart
    for dx, dy in ((1, 1), (2, 1), (1, 2), (2, 2), (3, 1)):
        cv.set(x0 + dx, y0 + dy, red)


def p_filler(cv, rng):
    base = hexc("4A2E3E")
    for y in range(cv.h):
        for x in range(cv.w):
            if cv.get(x, y)[3] == 0:
                c = shade(base, 1.0 + 0.12 * math.sin(x * 0.7 + y * 0.4) + rng.uniform(-0.08, 0.08))
                cv.set(x, y, c)


# ======================================================================================
# Geometry helpers (Minecraft element rotation conventions, JOML right-handed)
# ======================================================================================


def rot_point(p, axis, angle, origin, sign=1.0):
    a = math.radians(angle) * sign
    c, s = math.cos(a), math.sin(a)
    x, y, z = p[0] - origin[0], p[1] - origin[1], p[2] - origin[2]
    if axis == "x":
        y, z = y * c - z * s, y * s + z * c
    elif axis == "y":
        x, z = x * c + z * s, -x * s + z * c
    else:
        x, y = x * c - y * s, x * s + y * c
    return (x + origin[0], y + origin[1], z + origin[2])


def corners(frm, to):
    return [(x, y, z) for x in (frm[0], to[0]) for y in (frm[1], to[1]) for z in (frm[2], to[2])]


def world_corners(el, sign=1.0):
    pts = corners(el["from"], el["to"])
    r = el.get("rotation")
    if r and float(r["angle"]) != 0.0:
        pts = [rot_point(p, r["axis"], float(r["angle"]), r["origin"], sign) for p in pts]
    return pts


def rect_xz_overlap(pa, pb):
    """SAT test of two convex XZ quads (4 corner points each, any order: use hull of 8 corners)."""
    def hull(pts):
        pts = sorted(set((round(p[0], 6), round(p[2], 6)) for p in pts))
        if len(pts) <= 2:
            return pts

        def cross(o, a, b):
            return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
        lo, hi = [], []
        for p in pts:
            while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
                lo.pop()
            lo.append(p)
        for p in reversed(pts):
            while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
                hi.pop()
            hi.append(p)
        return lo[:-1] + hi[:-1]

    A, B = hull(pa), hull(pb)
    for poly in (A, B):
        for i in range(len(poly)):
            x1, z1 = poly[i]
            x2, z2 = poly[(i + 1) % len(poly)]
            nx, nz = z2 - z1, x1 - x2
            pa_ = [nx * p[0] + nz * p[1] for p in A]
            pb_ = [nx * p[0] + nz * p[1] for p in B]
            if max(pa_) <= min(pb_) + 1e-6 or max(pb_) <= min(pa_) + 1e-6:
                return False
    return True


# ======================================================================================
# Model builder
# ======================================================================================


class Model:
    def __init__(self, mid, ppu):
        self.id = mid
        self.ppu = ppu
        self.mats = {}        # name -> [w, h, painter, x, y]
        self.ribbons = set()  # base names that have _h/_v variants
        self.elements = []
        self.groups = []      # parallel to elements: group tag (for interpenetration checks)
        self.rng = random.Random(SEED + sum(map(ord, mid)) * 131)
        self.group_rot = None
        self.group = None

    # ---- materials -------------------------------------------------------------------
    def mat(self, name, w, h, painter):
        self.mats[name] = [w, h, painter, None, None]

    def ribbon(self, name, width_px, length_px, base, hi, lo, metallic=False, stitch=None, pattern=None):
        self.ribbons.add(name)
        self.mat(name + "_h", length_px, width_px, p_ribbon(base, hi, lo, True, metallic, stitch, pattern))
        self.mat(name + "_v", width_px, length_px, p_ribbon(base, hi, lo, False, metallic, stitch, pattern))

    def pack(self):
        order = sorted(self.mats, key=lambda n: (-self.mats[n][1], -self.mats[n][0], n))
        x = y = row_h = 0
        for n in order:
            w, h = self.mats[n][0], self.mats[n][1]
            if x + w > TEX:
                x, y, row_h = 0, y + row_h, 0
            if y + h > TEX or w > TEX:
                raise SystemExit("%s: atlas overflow placing %s (%dx%d)" % (self.id, n, w, h))
            self.mats[n][3], self.mats[n][4] = x, y
            x += w
            row_h = max(row_h, h)

    # ---- cubes ---------------------------------------------------------------------------
    def cube(self, name, frm, to, mat, faces=None, rot="group"):
        frm = [round(v, 4) for v in frm]
        to = [round(v, 4) for v in to]
        el = {"name": name, "from": frm, "to": to}
        if rot == "group":
            rot = self.group_rot
        if rot is not None:
            axis, angle, origin = rot
            if float(angle) != 0.0:
                el["rotation"] = {"angle": angle, "axis": axis, "origin": [round(v, 4) for v in origin]}
        dx, dy, dz = to[0] - frm[0], to[1] - frm[1], to[2] - frm[2]
        dims = {"north": (dx, dy), "south": (dx, dy), "east": (dz, dy), "west": (dz, dy),
                "up": (dx, dz), "down": (dx, dz)}
        fj = {}
        for f in FACES:
            spec = (faces or {}).get(f, mat)
            if isinstance(spec, str):
                spec = (spec,)
            m = spec[0]
            mode = spec[1] if len(spec) > 1 else "tile"
            frac = spec[2] if len(spec) > 2 else None
            fj[f] = {"uv": self.uv(m, mode, frac, dims[f]), "texture": "#tex"}
        el["faces"] = fj
        self.elements.append(el)
        self.groups.append(self.group)
        return el

    def uv(self, mat, mode, frac, dims):
        du, dv = dims
        if mat in self.ribbons:
            name = mat + ("_v" if du <= dv else "_h")
            rx, ry, rw, rh = self._rect(name)
            if du <= dv:  # across = u (fit), along = v (tile)
                ph = min(dv * self.ppu, rh)
                oy = self.rng.randint(0, int(math.floor(rh - ph)))
                u0, v0, u1, v1 = rx, ry + oy, rx + rw, ry + oy + ph
            else:
                pw = min(du * self.ppu, rw)
                ox = self.rng.randint(0, int(math.floor(rw - pw)))
                u0, v0, u1, v1 = rx + ox, ry, rx + ox + pw, ry + rh
        else:
            rx, ry, rw, rh = self._rect(mat)
            if mode == "fit":
                fx0, fy0, fx1, fy1 = frac or (0.0, 0.0, 1.0, 1.0)
                u0, v0, u1, v1 = rx + rw * fx0, ry + rh * fy0, rx + rw * fx1, ry + rh * fy1
            else:
                pw = min(du * self.ppu, rw)
                ph = min(dv * self.ppu, rh)
                ox = self.rng.randint(0, int(math.floor(rw - pw)))
                oy = self.rng.randint(0, int(math.floor(rh - ph)))
                u0, v0, u1, v1 = rx + ox, ry + oy, rx + ox + pw, ry + oy + ph
        s = 16.0 / TEX
        return [round(u0 * s, 4), round(v0 * s, 4), round(u1 * s, 4), round(v1 * s, 4)]

    def _rect(self, name):
        w, h, _, x, y = self.mats[name]
        return x, y, w, h

    def paint(self):
        cv = Canvas()
        rng = random.Random(SEED * 7 + sum(map(ord, self.id)) * 7919)
        for name in sorted(self.mats, key=lambda n: (self.mats[n][4], self.mats[n][3])):
            w, h, painter, x, y = self.mats[name]
            painter(cv, (x, y, w, h), rng)
        p_filler(cv, rng)
        return cv


def box(cx, cz, y0, y1, hw, hd):
    return [cx - hw, y0, cz - hd], [cx + hw, y1, cz + hd]


# ----------------------------------------------------------------------------------------
# Shared gift parts
# ----------------------------------------------------------------------------------------


def wrapped_gift(m, tag, cx, cz, y0, hw, hd, body_h, lid_h, ov, paper, lid_paper, rib, rw, t,
                 piping=None, piping_mat=None):
    """Body + overhanging lid + cross ribbons hugging both. Returns (lid_top, band_top_A, band_top_B)."""
    yb = y0 + body_h
    yl = yb + lid_h
    m.cube(tag + " body", *box(cx, cz, y0, yb, hw, hd), mat=paper)
    m.cube(tag + " lid", *box(cx, cz, yb, yl, hw + ov, hd + ov), mat=lid_paper)
    if piping:
        m.cube(tag + " lid piping", *box(cx, cz, yb - 0.06, yb + piping, hw + ov + 0.06, hd + ov + 0.06),
               mat=piping_mat or rib)
    r = rw / 2.0
    # body bands (top hidden under lid: requires ov > t)
    m.cube(tag + " ribbon front-back", [cx - r, y0 + 0.02, cz - hd - t], [cx + r, yb + 0.05, cz + hd + t], rib)
    m.cube(tag + " ribbon left-right", [cx - hw - t, y0 + 0.04, cz - r + 0.05], [cx + hw + t, yb + 0.08, cz + r - 0.05], rib)
    # lid bands
    ta, tb = yl + t, yl + t - 0.06
    m.cube(tag + " lid ribbon front-back", [cx - r - 0.04, yb - 0.1, cz - hd - ov - t],
           [cx + r + 0.04, ta, cz + hd + ov + t], rib)
    m.cube(tag + " lid ribbon left-right", [cx - hw - ov - t, yb - 0.08, cz - r + 0.01],
           [cx + hw + ov + t, tb, cz + r - 0.01], rib)
    return yl, ta, tb


def tilt_loop(m, name, cx, cz, yb, direction, s, L, H, wid, th, mat, angle=22.5):
    """Three-bar ribbon loop leaving the knot along `direction` (+x,-x,+z,-z), tilted upward."""
    sg = 1.0 if direction[0] == "+" else -1.0
    ax = direction[1]

    def span(a, b):
        return (min(cx + sg * a, cx + sg * b), max(cx + sg * a, cx + sg * b)) if ax == "x" else \
               (min(cz + sg * a, cz + sg * b), max(cz + sg * a, cz + sg * b))

    def mk(a0, a1, y0, y1, w0):
        lo, hi = span(a0, a1)
        if ax == "x":
            return [lo, y0, cz - w0], [hi, y1, cz + w0]
        return [cx - w0, y0, lo], [cx + w0, y1, hi]

    parts = [
        ("lower", mk(s, s + L, yb, yb + th, wid / 2.0)),
        ("upper", mk(s, s + L, yb + H - th, yb + H, wid / 2.0)),
        ("outer", mk(s + L - th, s + L + 0.06, yb + 0.05, yb + H - 0.05, wid / 2.0 - 0.06)),
    ]
    origin = (cx + sg * s, yb, cz) if ax == "x" else (cx, yb, cz + sg * s)
    raxis = "z" if ax == "x" else "x"
    best = None
    for a in (angle, -angle):
        top = max(rot_point(p, raxis, a, origin)[1] for p in corners(*parts[2][1]))
        if best is None or top > best[0]:
            best = (top, a)
    for pn, (f, t) in parts:
        m.cube(name + " " + pn, f, t, mat, rot=(raxis, best[1], origin))


def step_loop(m, name, cx, cz, yb, direction, s, L, H, wid, th, mat):
    """Axis-aligned 'D' loop for presents that are themselves Y-rotated (one rotation per cube)."""
    sg = 1.0 if direction[0] == "+" else -1.0
    ax = direction[1]

    def mk(a0, a1, y0, y1, w0):
        lo, hi = sorted((a0, a1))
        lo, hi = (cx + lo, cx + hi) if ax == "x" else (cz + lo, cz + hi)
        if ax == "x":
            return [lo, y0, cz - w0], [hi, y1, cz + w0]
        return [cx - w0, y0, lo], [cx + w0, y1, hi]

    w2 = wid / 2.0
    a = lambda v: sg * v  # noqa: E731
    c = min(0.3, th)  # pixel-rounded corners: bars stop short, the post is inset vertically
    m.cube(name + " lower", *mk(a(s), a(s + L - c + 0.06), yb, yb + th, w2), mat=mat)
    m.cube(name + " outer", *mk(a(s + L - th), a(s + L + 0.05), yb + c - 0.06, yb + H - c + 0.1, w2 - 0.05), mat=mat)
    m.cube(name + " crown", *mk(a(s + L * 0.3), a(s + L - c + 0.06), yb + H - th + 0.04, yb + H + 0.04, w2 - 0.02),
           mat=mat)
    m.cube(name + " rise", *mk(a(s - 0.05), a(s + L * 0.42), yb + H * 0.55 - th / 2, yb + H * 0.55 + th / 2, w2 - 0.08),
           mat=mat)


def display_block(gui_scale, gui_ty, ground_ty=3.0, head_ty=10.0, tp_scale=0.375, fp_scale=0.4):
    g = round(min(0.84, gui_scale * 1.28), 3)
    return {
        "gui": {"rotation": [30, 45, 0], "translation": [0, round(gui_ty * 1.15, 2), 0], "scale": [g, g, g]},
        "ground": {"rotation": [0, 0, 0], "translation": [0, ground_ty, 0], "scale": [0.4, 0.4, 0.4]},
        "fixed": dict((k, list(v)) for k, v in FIXED_DISPLAY.items()),
        "thirdperson_righthand": {"rotation": [75, 45, 0], "translation": [0, 2.5, 0],
                                  "scale": [tp_scale, tp_scale, tp_scale]},
        "firstperson_righthand": {"rotation": [0, 45, 0], "translation": [0, 0, 0],
                                  "scale": [fp_scale, fp_scale, fp_scale]},
        "head": {"rotation": [0, 0, 0], "translation": [0, head_ty, 0], "scale": [0.62, 0.62, 0.62]},
    }


# ======================================================================================
# 1. gift_purple - Sugarplum Velvet & Rose-Gold Gift
# ======================================================================================

PLUM = hexc("5E1E63")
PLUM_SHEEN = hexc("9A4C9C")
PLUM_DK = hexc("2E0B33")
STAR_CORE = hexc("FFE9A6")
STAR_ARM = hexc("D9A441")
RG = hexc("D79A86")
RG_HI = hexc("FFE0D2")
RG_LO = hexc("8E5546")
GOLD = hexc("E0AE3E")
GOLD_HI = hexc("FFF0A8")
GOLD_LO = hexc("8C5E12")


def build_purple():
    m = Model("gift_purple", 2.5)
    m.mat("velvet", 20, 28, p_velvet_stars(PLUM, PLUM_SHEEN, PLUM_DK, STAR_CORE, STAR_ARM))
    m.mat("velvet_lid", 22, 22, p_velvet_stars(shade(PLUM, 0.86), PLUM_SHEEN, PLUM_DK, STAR_CORE, STAR_ARM,
                                               density=0.7))
    m.ribbon("rg", 5, 28, RG, RG_HI, RG_LO, metallic=True)
    m.ribbon("rgbow", 5, 12, shade(RG, 1.04), RG_HI, RG_LO, metallic=True)
    m.mat("rg_knot", 8, 8, p_knot(RG, RG_HI, RG_LO))
    m.mat("rg_metal", 8, 8, p_metal(RG, RG_HI, RG_LO, sparkle=(255, 240, 230)))
    m.mat("gold", 8, 8, p_metal(GOLD, GOLD_HI, GOLD_LO, sparkle=(255, 255, 230)))
    m.mat("star", 6, 6, p_star_tag(GOLD, GOLD_HI, GOLD_LO))
    m.pack()

    cx = cz = 8.0
    hw = hd = 3.75
    m.group = "purple"
    # base trim (lowest layer - the only face on y=0 under the body)
    m.cube("rose-gold base trim", *box(cx, cz, 0.0, 0.4, hw + 0.12, hd + 0.12), mat="rg_metal")
    lid_top, ta, tb = wrapped_gift(m, "gift", cx, cz, 0.05, hw, hd, 10.7, 1.6, 0.36, "velvet", "velvet_lid",
                                   "rg", 1.8, 0.3, piping=0.28, piping_mat="rg_metal")
    # rose-gold corner piping on the four vertical edges
    for i, (sx, sz) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        px, pz = cx + sx * hw, cz + sz * hd
        m.cube("corner piping %d" % i, [px - 0.16, 0.42, pz - 0.16], [px + 0.16, 10.69, pz + 0.16], "rg_metal")
    # beveled lid top + ribbons over the bevel
    bev_top = lid_top + 0.4
    m.cube("lid bevel", *box(cx, cz, lid_top - 0.05, bev_top, hw - 0.05, hd - 0.05), mat="velvet_lid")
    m.cube("bevel ribbon front-back", [cx - 0.92, lid_top + 0.1, cz - hd + 0.05 - 0.3],
           [cx + 0.92, bev_top + 0.3, cz + hd - 0.05 + 0.3], "rg")
    m.cube("bevel ribbon left-right", [cx - hw + 0.05 - 0.3, lid_top + 0.12, cz - 0.91],
           [cx + hw - 0.05 + 0.3, bev_top + 0.25, cz + 0.91], "rg")
    for i, (sx, sz) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        px, pz = cx + sx * (hw + 0.1), cz + sz * (hd + 0.1)
        m.cube("lid corner stud %d" % i, [px - 0.3, lid_top - 0.3, pz - 0.3], [px + 0.3, lid_top + 0.12, pz + 0.3],
               "rg_metal")

    # ---- sculpted multi-loop bow --------------------------------------------------------
    yb = bev_top + 0.3
    m.cube("bow knot", [cx - 0.95, yb - 0.15, cz - 0.95], [cx + 0.95, yb + 1.55, cz + 0.95], "rg_knot")
    m.cube("bow knot wrap", [cx - 1.05, yb + 0.35, cz - 0.6], [cx + 1.05, yb + 1.05, cz + 0.6], "rg")
    for d in ("+x", "-x"):
        tilt_loop(m, "main loop " + d, cx, cz, yb, d, 0.75, 3.2, 2.3, 1.6, 0.35, "rgbow", 22.5)
    for d in ("+z", "-z"):
        tilt_loop(m, "main loop " + d, cx, cz, yb + 0.1, d, 0.8, 2.7, 1.95, 1.5, 0.33, "rgbow", 22.5)
    # four lower diagonal petal loops (flat, rotated 45 deg around the knot)
    for i, ang in enumerate((45.0, -45.0)):
        for d in ("+x", "-x"):
            sg = 1.0 if d[0] == "+" else -1.0
            x0, x1 = sorted((cx + sg * 0.7, cx + sg * 3.0))
            o = (cx, yb, cz)
            m.cube("petal %d%s lower" % (i, d), [x0, yb - 0.05, cz - 0.62], [x1, yb + 0.28, cz + 0.62], "rgbow",
                   rot=("y", ang, o))
            m.cube("petal %d%s upper" % (i, d), [x0 + 0.05, yb + 0.95, cz - 0.58], [x1 - 0.25, yb + 1.25, cz + 0.58],
                   "rgbow", rot=("y", ang, o))
            xo0, xo1 = (x1 - 0.32, x1 + 0.04) if sg > 0 else (x0 - 0.04, x0 + 0.32)
            m.cube("petal %d%s outer" % (i, d), [xo0, yb, cz - 0.55], [xo1, yb + 1.2, cz + 0.55], "rgbow",
                   rot=("y", ang, o))
    # two tails draped over the front lid edge (south = +z), V-notched ends
    front = cz + hd + 0.36 + 0.3
    for i, sg in enumerate((-1.0, 1.0)):
        tx = cx + sg * 0.55
        m.cube("tail %d top" % i, [tx - 0.55, yb - 0.02, cz + 0.9], [tx + 0.55, yb + 0.28, front + 0.05], "rgbow",
               rot=("y", sg * 22.5, (tx, yb, cz + 0.9)))
        hx = tx + sg * 1.4
        m.cube("tail %d drape" % i, [hx - 0.55, 8.7, front + 0.02], [hx + 0.55, yb + 0.1, front + 0.32], "rgbow",
               rot=("z", sg * 22.5, (hx, yb, front)))
        m.cube("tail %d notch a" % i, [hx - 0.6, 8.35, front + 0.04], [hx - 0.05, 9.0, front + 0.3], "rgbow",
               rot=("z", sg * 22.5, (hx, yb, front)))
        m.cube("tail %d notch b" % i, [hx + 0.05, 8.35, front + 0.04], [hx + 0.6, 9.0, front + 0.3], "rgbow",
               rot=("z", sg * 22.5, (hx, yb, front)))

    # ---- tiny golden star gift tag dangling on the front face ----------------------------
    bz = cz + hd  # body front face
    sx, sy = 10.15, 6.55
    m.cube("tag cord", [sx - 0.13, sy + 1.25, bz + 0.04], [sx + 0.13, 10.66, bz + 0.3], "gold")
    m.cube("tag ring", [sx - 0.3, sy + 1.05, bz + 0.03], [sx + 0.3, sy + 1.5, bz + 0.33], "gold")
    m.cube("star centre", [sx - 0.55, sy - 0.55, bz + 0.05], [sx + 0.55, sy + 0.55, bz + 0.5], "star",
           faces={"south": ("star", "fit")}, rot=("z", 45.0, (sx, sy, bz)))
    m.cube("star bar h", [sx - 1.15, sy - 0.22, bz + 0.07], [sx + 1.15, sy + 0.22, bz + 0.4], "gold")
    m.cube("star bar v", [sx - 0.22, sy - 1.2, bz + 0.09], [sx + 0.22, sy + 1.2, bz + 0.42], "gold")
    m.cube("star diag a", [sx - 0.8, sy - 0.17, bz + 0.06], [sx + 0.8, sy + 0.17, bz + 0.36], "gold",
           rot=("z", 45.0, (sx, sy, bz)))
    m.cube("star diag b", [sx - 0.8, sy - 0.17, bz + 0.08], [sx + 0.8, sy + 0.17, bz + 0.34], "gold",
           rot=("z", -45.0, (sx, sy, bz)))
    return m, display_block(0.58, 0.0, ground_ty=3.0, head_ty=9.0)


# ======================================================================================
# 2. gift_kraft - Nordic Kraft & Pine Parcel
# ======================================================================================

FOREST = hexc("1F4D2B")
FOREST_HI = hexc("4F8F5A")
FOREST_LO = hexc("0D2614")


def build_kraft():
    m = Model("gift_kraft", 2.0)
    m.mat("kraft_front", 34, 18, p_kraft_panel(flakes=((0.2, 0.45), (0.8, 0.45))))
    m.mat("kraft_end", 22, 18, p_kraft_panel(flakes=((0.5, 0.42),)))
    m.mat("kraft_top", 34, 22, p_kraft_panel(border=False, frame=True, flakes=((0.2, 0.3), (0.8, 0.7))))
    m.mat("kraft", 10, 8, p_kraft)
    m.ribbon("green", 5, 16, FOREST, FOREST_HI, FOREST_LO, stitch=hexc("A99A62"))
    m.ribbon("greenbow", 5, 10, shade(FOREST, 1.08), FOREST_HI, FOREST_LO)
    m.mat("green_knot", 6, 6, p_knot(FOREST, FOREST_HI, FOREST_LO))
    m.mat("twine_h", 16, 2, p_twine(True))
    m.mat("twine_v", 2, 16, p_twine(False))
    m.mat("pinecone", 8, 8, p_pinecone)
    m.mat("needles", 12, 4, p_needles)
    m.mat("label", 6, 5, p_label)
    m.mat("crease", 10, 3, lambda cv, R, rng: [cv.set(X, Y, shade(mix(KRAFT_DK, KRAFT, 0.4 + 0.2 * (y == 0)),
                                                                     1 + rng.uniform(-.06, .06)))
                                                  for x, y, X, Y in cells(R)])
    m.pack()
    cx, cz = 8.0, 8.0
    hw, hd, H = 6.5, 4.25, 7.0
    kf = {"north": ("kraft_front", "fit"), "south": ("kraft_front", "fit"), "east": ("kraft_end", "fit"),
          "west": ("kraft_end", "fit"), "up": ("kraft_top", "fit"), "down": "kraft"}
    m.group = "kraft"
    m.cube("kraft parcel", *box(cx, cz, 0.0, H, hw, hd), mat="kraft", faces=kf)
    # crisp folded corner edges (vertical) + top paper overlap seam
    for i, (sx, sz) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        px, pz = cx + sx * hw, cz + sz * hd
        m.cube("folded edge %d" % i, [px - 0.14, 0.05, pz - 0.14], [px + 0.14, H - 0.04, pz + 0.14], "crease")
    m.cube("top fold seam", [cx - hw + 0.02, H - 0.05, cz + 1.75], [cx + hw - 0.02, H + 0.27, cz + 2.3], "kraft",
           faces={"up": "crease", "south": "crease"})
    m.cube("top fold lap", [cx - hw + 0.04, H - 0.06, cz + 2.3], [cx + hw - 0.04, H + 0.2, cz + 4.1], "kraft")
    # folded end flaps on both ends: inverted V creases + top flap edge + tape
    for i, sx in enumerate((-1.0, 1.0)):
        ex = cx + sx * hw
        x0, x1 = sorted((ex - sx * 0.1, ex + sx * 0.16))
        for j, sz in enumerate((-1.0, 1.0)):
            zc, yc = cz + sz * 2.1, 2.1
            m.cube("end %d crease %d" % (i, j), [x0, yc - 0.15, zc - 2.55], [x1, yc + 0.15, zc + 2.55], "crease",
                   rot=("x", 45.0 * sz * sx * sx, (ex, yc, zc)))
        m.cube("end %d top flap edge" % i, [x0 - 0.01, 4.55, cz - hd + 0.3], [x1 + 0.01, 4.85, cz + hd - 0.3], "crease")
        xa, xb = sorted((ex - sx * 0.05, ex + sx * 0.3))
        m.cube("end %d tape" % i, [xa, 3.55, cz - 1.0], [xb, 4.7, cz + 1.0], "label")
    # deep forest-green ribbon around the short way (front-top-back), raised 0.35
    r = 1.0
    m.cube("green ribbon", [cx - r, 0.02, cz - hd - 0.35], [cx + r, H + 0.35, cz + hd + 0.35], "green")
    # crossed baker's twine: two strands the long way, two flanking the ribbon the short way
    tw_h = {"north": "twine_h", "south": "twine_h", "up": "twine_h", "down": "twine_h",
            "east": "twine_v", "west": "twine_v"}
    for j, dz in enumerate((-0.45, 0.45)):
        z = cz + dz
        m.cube("twine long %d" % j, [cx - hw - 0.28, 0.04 + j * 0.02, z - 0.13], [cx + hw + 0.28, H + 0.28 - j * 0.03,
                                                                                  z + 0.13], "twine_h", faces=tw_h)
    tw_v = {"north": "twine_v", "south": "twine_v", "up": "twine_v", "down": "twine_v",
            "east": "twine_h", "west": "twine_h"}
    for j, dx in enumerate((-1.35, 1.35)):
        x = cx + dx
        m.cube("twine short %d" % j, [x - 0.13, 0.03 + j * 0.02, cz - hd - 0.27 - j * 0.01],
               [x + 0.13, H + 0.31 - j * 0.02, cz + hd + 0.27 + j * 0.01], "twine_v", faces=tw_v)

    # ---- rustic topper -------------------------------------------------------------------
    yb = H + 0.35
    m.cube("green knot", [cx - 0.9, yb - 0.2, cz - 0.85], [cx + 0.9, yb + 1.1, cz + 0.85], "green_knot")
    for d in ("+z", "-z"):
        tilt_loop(m, "green loop " + d, cx, cz, yb, d, 0.6, 2.4, 1.55, 1.5, 0.32, "greenbow", 22.5)
    for i, sg in enumerate((-1.0, 1.0)):
        z0, z1 = sorted((cz + sg * 0.5, cz + sg * 3.3))
        m.cube("green tail %d" % i, [cx - 0.55, yb - 0.05, z0], [cx + 0.55, yb + 0.25, z1], "greenbow",
               rot=("y", sg * 22.5, (cx, yb, cz)))
    # twine bow (two small cream loops along x)
    for d in ("+x", "-x"):
        tilt_loop(m, "twine loop " + d, cx, cz, yb + 0.15, d, 0.75, 1.4, 1.0, 0.42, 0.25, "twine_h", 45.0)
    # pine sprigs tucked into the knot
    for i, ang in enumerate((22.5, -22.5)):
        sg = 1.0 if i == 0 else -1.0
        o = (cx, yb, cz)
        x0, x1 = sorted((cx + sg * 0.6, cx + sg * 4.3))
        m.cube("pine sprig %d stem" % i, [x0, yb + 0.02, cz - 0.4], [x1, yb + 0.32, cz + 0.4], "needles",
               rot=("y", ang, o))
        for k, frac in enumerate((0.35, 0.65)):
            px = cx + sg * (0.6 + 3.7 * frac)
            m.cube("pine sprig %d needles %d" % (i, k), [px - 0.9, yb + 0.06 + 0.02 * k, cz - 0.16],
                   [px + 0.9, yb + 0.31 + 0.02 * k, cz + 0.16], "needles", rot=("y", 45.0 * sg, (px, yb, cz)))
    # miniature pinecone nestled upright against the knot
    pcx, pcz, py = cx - 0.15, cz + 1.25, yb + 0.3
    layers = [(0.0, 0.45, 0.65), (0.4, 1.05, 1.35), (1.0, 1.7, 1.75), (1.65, 2.25, 1.5), (2.2, 2.7, 1.0),
              (2.65, 2.95, 0.5)]
    for k, (a, b, s) in enumerate(layers):
        m.cube("pinecone scale %d" % k, [pcx - s / 2, py + a, pcz - s / 2], [pcx + s / 2, py + b, pcz + s / 2],
               "pinecone")
    for k, (a, b, s) in enumerate(((0.45, 1.0, 1.2), (1.08, 1.62, 1.5), (1.7, 2.2, 1.2))):
        m.cube("pinecone scale diag %d" % k, [pcx - s / 2, py + a, pcz - s / 2], [pcx + s / 2, py + b, pcz + s / 2],
               "pinecone", rot=("y", 45.0, (pcx, py, pcz)))
    # rustic paper name-tag on twine, hanging on the front face
    fz = cz + hd
    m.cube("tag string", [cx + 2.6, 3.35, fz + 0.02], [cx + 2.85, H - 0.05, fz + 0.27], "twine_v",
           rot=("z", -22.5, (cx + 2.7, H, fz)))
    m.cube("name tag", [cx + 3.0, 1.55, fz + 0.03], [cx + 4.9, 2.9, fz + 0.3], "label",
           faces={"south": ("label", "fit")}, rot=("z", 22.5, (cx + 3.95, 2.2, fz)))
    return m, display_block(0.6, 1.5, ground_ty=3.5, head_ty=11.0)


# ======================================================================================
# 3. gift_stack - Double-Stacked Holiday Gifts
# ======================================================================================

NAVY = hexc("1B2550")
NAVY_DK = hexc("0B1130")
SILVER = hexc("BFC7D4")
SILVER_HI = hexc("F4F7FF")
SILVER_LO = hexc("6F7889")
RUBY = hexc("A3172C")
RUBY_DK = hexc("5C0A17")


def build_stack():
    m = Model("gift_stack", 2.0)
    m.mat("navy", 24, 14, p_stripes(NAVY, SILVER, SILVER_HI, hexc("7D8AA8"), period=7, width=2, dark=NAVY_DK))
    m.mat("navy_lid", 24, 24, p_stripes(shade(NAVY, 0.9), SILVER_LO, SILVER, hexc("5F6B8C"), period=6, width=1,
                                        dark=NAVY_DK))
    m.mat("ruby", 16, 12, p_polka(RUBY, RUBY_DK, GOLD, GOLD_HI, GOLD_LO, spacing=5))
    m.mat("ruby_lid", 16, 16, p_polka(shade(RUBY, 0.9), RUBY_DK, GOLD, GOLD_HI, GOLD_LO, spacing=4))
    m.ribbon("silver", 5, 24, SILVER, SILVER_HI, SILVER_LO, metallic=True)
    m.ribbon("gold", 5, 16, GOLD, GOLD_HI, GOLD_LO, metallic=True)
    m.ribbon("goldbow", 5, 10, shade(GOLD, 1.05), GOLD_HI, GOLD_LO, metallic=True)
    m.mat("gold_knot", 6, 6, p_knot(GOLD, GOLD_HI, GOLD_LO))
    m.mat("silver_metal", 6, 6, p_metal(SILVER, SILVER_HI, SILVER_LO, sparkle=(255, 255, 255)))
    m.pack()
    cx = cz = 8.0
    # ---------------- bottom box: midnight navy & silver stripes -------------------------
    m.group = "bottom"
    m.cube("bottom base trim", *box(cx, cz, 0.0, 0.35, 5.62, 5.62), mat="silver_metal")
    lid_top, ta, tb = wrapped_gift(m, "bottom", cx, cz, 0.05, 5.5, 5.5, 5.45, 1.0, 0.4, "navy", "navy_lid", "silver",
                                   2.0, 0.3, piping=0.22, piping_mat="silver_metal")
    for i, (sx, sz) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        px, pz = cx + sx * 5.9, cz + sz * 5.9
        m.cube("bottom lid corner cap %d" % i, [px - 0.4, lid_top - 1.04, pz - 0.4], [px + 0.4, lid_top + 0.1,
                                                                                    pz + 0.4], "silver_metal")
    # silver tails escaping from under the top box, draping over the front-right lid edge
    fz = cz + 5.5 + 0.4 + 0.3
    for i, (x, sg) in enumerate(((cx + 2.4, -1.0), (cx + 3.4, 1.0))):
        # flat run on the lid (front end swings outward), then a splayed drape over the front edge
        m.cube("silver tail %d top" % i, [x - 0.5, ta - 0.02, cz + 3.2], [x + 0.5, ta + 0.26, fz + 0.04], "silver",
               rot=("y", sg * 22.5, (x, ta, cz + 3.2)))
        hx = x + sg * 1.1
        m.cube("silver tail %d drape" % i, [hx - 0.5, 4.1, fz + 0.03], [hx + 0.5, ta + 0.2, fz + 0.31], "silver",
               rot=("z", sg * 22.5, (hx, ta, fz)))
    # silver snowflake sticker on the front of the bottom box
    sx, sy, sz = cx - 3.3, 2.9, cz + 5.5
    m.cube("sticker bar h", [sx - 1.0, sy - 0.18, sz + 0.02], [sx + 1.0, sy + 0.18, sz + 0.3], "silver_metal")
    m.cube("sticker bar v", [sx - 0.18, sy - 1.0, sz + 0.03], [sx + 0.18, sy + 1.0, sz + 0.32], "silver_metal")
    m.cube("sticker diag a", [sx - 0.8, sy - 0.15, sz + 0.04], [sx + 0.8, sy + 0.15, sz + 0.3], "silver_metal",
           rot=("z", 45.0, (sx, sy, sz)))
    m.cube("sticker diag b", [sx - 0.8, sy - 0.15, sz + 0.05], [sx + 0.8, sy + 0.15, sz + 0.31], "silver_metal",
           rot=("z", -45.0, (sx, sy, sz)))

    # ---------------- top box: ruby & gold polka dots, rotated 22.5 deg -------------------
    y0 = lid_top + 0.05  # sits on the lid (silver bands slip underneath it)
    m.group = "top"
    m.group_rot = ("y", 22.5, (cx, y0, cz))
    ltop, ta2, tb2 = wrapped_gift(m, "top", cx, cz, y0, 3.5, 3.5, 4.55, 0.85, 0.32, "ruby", "ruby_lid", "gold",
                                  1.5, 0.25, piping=0.2, piping_mat="gold")
    yb = ta2
    m.cube("gold bow knot", [cx - 0.8, yb - 0.1, cz - 0.8], [cx + 0.8, yb + 1.35, cz + 0.8], "gold_knot")
    for d in ("+x", "-x"):
        step_loop(m, "gold loop " + d, cx, cz, yb, d, 0.6, 2.55, 2.4, 1.5, 0.32, "goldbow")
    for d in ("+z", "-z"):
        step_loop(m, "gold loop " + d, cx, cz, yb + 0.06, d, 0.65, 1.75, 1.4, 1.2, 0.3, "goldbow")
    # little upright centre loop crowning the bow
    m.cube("crown loop left", [cx - 0.6, yb + 1.3, cz - 0.5], [cx - 0.26, yb + 3.1, cz + 0.5], "goldbow")
    m.cube("crown loop right", [cx + 0.26, yb + 1.3, cz - 0.48], [cx + 0.6, yb + 3.1, cz + 0.48], "goldbow")
    m.cube("crown loop top", [cx - 0.65, yb + 2.85, cz - 0.52], [cx + 0.65, yb + 3.2, cz + 0.52], "goldbow")
    # gold tails lying on the lid, hanging over the front edge of the top box
    for i, sg in enumerate((-1.0, 1.0)):
        x = cx + sg * 1.25
        z0, z1 = cz + 0.7, cz + 3.5 + 0.32 + 0.25 + 0.05
        m.cube("gold tail %d top" % i, [x - 0.45, ta2 - 0.04, z0], [x + 0.45, ta2 + 0.22, z1], "goldbow")
        m.cube("gold tail %d drape" % i, [x - 0.42, ltop - 1.9, z1 - 0.02], [x + 0.42, ta2 + 0.2, z1 + 0.27],
               "goldbow")
    m.group_rot = None
    return m, display_block(0.56, 0.2, ground_ty=3.0, head_ty=9.0)


# ======================================================================================
# 4. gift_trio - Festive Mini-Gift Cluster
# ======================================================================================

CRIMSON = hexc("B01E2A")
CRIMSON_DK = hexc("5E0A12")
EMERALD = hexc("1E7A46")
EMERALD_DK = hexc("0B3E22")
WGOLD = hexc("E2B04A")
WGOLD_DK = hexc("9C6A1C")
ICE = hexc("8FD3F2")
ICE_HI = hexc("E6F8FF")
ICE_LO = hexc("3C7FA8")
RED = hexc("C8202E")
RED_HI = hexc("FF8A8A")
RED_LO = hexc("6A0B12")

TRIO_LAYOUT = {
    # name: (cx, cz, angle)
    "crimson": (5.0, 10.6, -22.5),
    "emerald": (9.7, 5.0, 22.5),
    "gold": (11.8, 12.1, 0.0),
}


def build_trio():
    m = Model("gift_trio", 2.5)
    m.mat("crimson", 14, 13, p_lattice(CRIMSON, CRIMSON_DK, GOLD_LO, GOLD, spacing=8))
    m.mat("emerald", 13, 17, p_snowflake_paper(EMERALD, EMERALD_DK, SILVER_HI, SILVER, spacing=7))
    m.mat("wgold", 14, 11, p_argyle(WGOLD, WGOLD_DK, ICE, ICE_HI, period=5))
    m.mat("lid_crimson", 16, 16, p_lattice(shade(CRIMSON, 0.9), CRIMSON_DK, GOLD_LO, GOLD, spacing=8))
    m.mat("lid_emerald", 14, 14, p_snowflake_paper(shade(EMERALD, 0.9), EMERALD_DK, SILVER_HI, SILVER, spacing=7))
    m.mat("lid_wgold", 15, 14, p_argyle(shade(WGOLD, 0.95), WGOLD_DK, ICE, ICE_HI, period=4))
    m.ribbon("gold", 4, 20, GOLD, GOLD_HI, GOLD_LO, metallic=True)
    m.ribbon("silver", 4, 20, SILVER, SILVER_HI, SILVER_LO, metallic=True)
    m.ribbon("ice", 4, 16, ICE, ICE_HI, ICE_LO)
    m.ribbon("red", 4, 10, RED, RED_HI, RED_LO)
    m.mat("gold_knot", 5, 5, p_knot(GOLD, GOLD_HI, GOLD_LO))
    m.mat("red_knot", 5, 5, p_knot(RED, RED_HI, RED_LO))
    m.mat("ice_knot", 5, 5, p_knot(ICE, ICE_HI, ICE_LO))
    m.pack()

    # ---- A: petite crimson & gold cube (front-left, -22.5) ------------------------------
    cx, cz, ang = TRIO_LAYOUT["crimson"]
    m.group, m.group_rot = "crimson", ("y", ang, (cx, 0.0, cz))
    _, ta, _ = wrapped_gift(m, "crimson", cx, cz, 0.0, 2.75, 2.75, 4.3, 0.7, 0.28, "crimson", "lid_crimson", "gold",
                            1.3, 0.24)
    yb = ta
    m.cube("crimson knot", [cx - 0.65, yb - 0.1, cz - 0.65], [cx + 0.65, yb + 1.0, cz + 0.65], "gold_knot")
    for d in ("+x", "-x"):
        step_loop(m, "crimson loop " + d, cx, cz, yb, d, 0.5, 1.75, 1.5, 1.1, 0.27, "gold")
    for d in ("+z", "-z"):
        step_loop(m, "crimson loop " + d, cx, cz, yb + 0.05, d, 0.55, 1.4, 1.2, 1.0, 0.26, "gold")

    # ---- B: petite tall emerald & silver (back, centre-right, +22.5) ---------------------
    cx, cz, ang = TRIO_LAYOUT["emerald"]
    m.group, m.group_rot = "emerald", ("y", ang, (cx, 0.0, cz))
    _, ta, _ = wrapped_gift(m, "emerald", cx, cz, 0.0, 2.5, 2.5, 6.75, 0.75, 0.28, "emerald", "lid_emerald", "silver",
                            1.2, 0.24)
    yb = ta
    m.cube("emerald knot", [cx - 0.6, yb - 0.1, cz - 0.6], [cx + 0.6, yb + 0.95, cz + 0.6], "red_knot")
    for d in ("+x", "-x"):
        step_loop(m, "emerald red loop " + d, cx, cz, yb, d, 0.45, 1.6, 1.45, 1.05, 0.27, "red")
    for d in ("+z", "-z"):
        step_loop(m, "emerald red loop " + d, cx, cz, yb + 0.05, d, 0.5, 1.3, 1.15, 0.95, 0.26, "red")
    for i, sg in enumerate((-1.0, 1.0)):  # red tails down the front of the tall box
        x = cx + sg * 0.5
        z1 = cz + 2.5 + 0.28 + 0.24 + 0.04
        m.cube("emerald tail %d drape" % i, [x - 0.36, 4.6 + 0.4 * i, z1 - 0.02], [x + 0.36, ta + 0.18, z1 + 0.25],
               "red")
        m.cube("emerald tail %d top" % i, [x - 0.4, ta - 0.03, cz + 0.6], [x + 0.4, ta + 0.23, z1 + 0.02], "red")

    # ---- C: petite warm-gold & icy-blue flat gift (front-right, 0) ----------------------
    cx, cz, ang = TRIO_LAYOUT["gold"]
    m.group, m.group_rot = "gold", None
    _, ta, tb = wrapped_gift(m, "gold", cx, cz, 0.0, 2.7, 2.4, 3.35, 0.65, 0.26, "wgold", "lid_wgold", "ice",
                             1.3, 0.22)
    yb = ta
    m.cube("gold box knot", [cx - 0.65, yb - 0.1, cz - 0.6], [cx + 0.65, yb + 0.9, cz + 0.6], "ice_knot")
    for d in ("+x", "-x"):
        tilt_loop(m, "icy loop " + d, cx, cz, yb, d, 0.5, 1.7, 1.25, 1.1, 0.27, "ice", 22.5)
    for d in ("+z", "-z"):
        tilt_loop(m, "icy loop " + d, cx, cz, yb + 0.05, d, 0.55, 1.3, 1.0, 1.0, 0.26, "ice", 22.5)
    for i, sg in enumerate((-1.0, 1.0)):
        z0, z1 = sorted((cz + 0.55, cz + 2.4))
        m.cube("icy tail %d" % i, [cx + sg * 0.6 - 0.35, yb - 0.03, z0], [cx + sg * 0.6 + 0.35, yb + 0.23, z1], "ice",
               rot=("y", sg * 22.5, (cx + sg * 0.6, yb, z0)))
    m.group_rot = None
    return m, display_block(0.62, 1.6, ground_ty=3.5, head_ty=11.0)


# ======================================================================================
# Output
# ======================================================================================


def write(model, display):
    mid = model.id
    png = model.paint().png_bytes()
    model_json = {
        "credit": "BlimpCustoms - generated by tools/gen_gifts_opus.py",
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


# ======================================================================================
# Validation
# ======================================================================================

FACE_PLANE = {  # face -> (axis index, use 'to' (True) or 'from', other two axes)
    "north": (2, False, (0, 1)), "south": (2, True, (0, 1)),
    "west": (0, False, (2, 1)), "east": (0, True, (2, 1)),
    "down": (1, False, (0, 2)), "up": (1, True, (0, 2)),
}


def rot_key(el):
    r = el.get("rotation")
    if not r or float(r["angle"]) == 0.0:
        return None
    return (r["axis"], float(r["angle"]), tuple(round(v, 4) for v in r["origin"]))


def coplanar_faces(els):
    out = []
    for i in range(len(els)):
        for j in range(i + 1, len(els)):
            a, b = els[i], els[j]
            if rot_key(a) != rot_key(b):
                continue
            for f, (ax, use_to, (u, v)) in FACE_PLANE.items():
                pa = a["to"][ax] if use_to else a["from"][ax]
                pb = b["to"][ax] if use_to else b["from"][ax]
                if abs(pa - pb) > 1e-4:
                    continue
                ou = min(a["to"][u], b["to"][u]) - max(a["from"][u], b["from"][u])
                ov = min(a["to"][v], b["to"][v]) - max(a["from"][v], b["from"][v])
                if ou > 1e-4 and ov > 1e-4:
                    out.append("coplanar %s faces: '%s' & '%s' (%.3fx%.3f)" % (f, a["name"], b["name"], ou, ov))
    return out


def world_bounds(els):
    res = []
    for sign in (1.0, -1.0):
        lo, hi = [1e9] * 3, [-1e9] * 3
        for el in els:
            for p in world_corners(el, sign):
                for k in range(3):
                    lo[k], hi[k] = min(lo[k], p[k]), max(hi[k], p[k])
        res.append((lo, hi))
    return res


def validate(model, paths, lo_cubes=45, hi_cubes=85):
    mid = model.id
    errs = []
    with open(paths["item"], encoding="utf-8") as fh:
        if json.load(fh) != {"model": {"type": "minecraft:model", "model": "%s:item/%s" % (NAMESPACE, mid)}}:
            errs.append("item definition mismatch")
    with open(paths["model"], encoding="utf-8") as fh:
        mj = json.load(fh)
    with open(paths["texture"], "rb") as fh:
        data = fh.read()
    rows = None
    try:
        w, h, rows = decode_png_rgba(data)
        if (w, h) != (TEX, TEX):
            errs.append("texture size %dx%d" % (w, h))
    except Exception as exc:  # noqa: BLE001
        errs.append("png: %s" % exc)
    if mj.get("texture_size") != [TEX, TEX]:
        errs.append("texture_size")
    tex = "%s:item/%s" % (NAMESPACE, mid)
    if mj.get("textures") != {"tex": tex, "particle": tex}:
        errs.append("textures block")
    disp = mj.get("display", {})
    for k in ("gui", "ground", "fixed", "thirdperson_righthand", "firstperson_righthand", "head"):
        d = disp.get(k)
        if not d:
            errs.append("missing display." + k)
            continue
        if any(abs(v) > 80 for v in d["translation"]) or any(not (0 < v <= 4) for v in d["scale"]):
            errs.append("display.%s out of range" % k)
    if disp.get("fixed") != FIXED_DISPLAY:
        errs.append("display.fixed must be exactly %r" % FIXED_DISPLAY)

    els = mj["elements"]
    if not (lo_cubes <= len(els) <= hi_cubes):
        errs.append("cube count %d outside [%d, %d]" % (len(els), lo_cubes, hi_cubes))
    for i, el in enumerate(els):
        tag = "%s#%d(%s)" % (mid, i, el.get("name"))
        f, t = el["from"], el["to"]
        for a in range(3):
            if not (-16 <= f[a] <= 32 and -16 <= t[a] <= 32):
                errs.append("%s coord out of [-16,32]" % tag)
            if not (f[a] < t[a]):
                errs.append("%s from >= to on axis %d" % (tag, a))
            if t[a] - f[a] < 0.25 - 1e-9:
                errs.append("%s axis %d thickness %.3f < 0.25" % (tag, a, t[a] - f[a]))
        r = el.get("rotation")
        if r:
            if float(r["angle"]) not in VALID_ANGLES or r["axis"] not in ("x", "y", "z"):
                errs.append("%s bad rotation %r" % (tag, r))
            if any(not (-16 <= v <= 32) for v in r["origin"]):
                errs.append("%s rotation origin out of range" % tag)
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
            if rows is not None:
                s = TEX / 16.0
                x0, y0 = int(math.floor(uv[0] * s + 1e-6)), int(math.floor(uv[1] * s + 1e-6))
                x1, y1 = int(math.ceil(uv[2] * s - 1e-6)), int(math.ceil(uv[3] * s - 1e-6))
                if any(rows[yy][xx][3] != 255 for yy in range(y0, max(y1, y0 + 1)) for xx in range(x0, max(x1, x0 + 1))):
                    errs.append("%s/%s samples transparent texel" % (tag, fn))
    # texture richness: every material region must have real pixel variety
    if rows is not None:
        for name, (w, h, _, x, y) in model.mats.items():
            cols = set(rows[yy][xx] for yy in range(y, y + h) for xx in range(x, x + w))
            if len(cols) < min(8, w * h // 2):
                errs.append("material %s looks flat (%d colours)" % (name, len(cols)))
        if any(rows[yy][xx][3] != 255 for yy in range(TEX) for xx in range(TEX)):
            errs.append("atlas has transparent texels")
    errs.extend(coplanar_faces(els))
    bounds = world_bounds(els)
    for lo, hi in bounds:
        if min(lo) < -16 - EPS or max(hi) > 32 + EPS:
            errs.append("rotated bounds exceed [-16,32]")
        if lo[1] < -EPS:
            errs.append("rotated geometry dips below y=0 (%.3f)" % lo[1])
    return errs, els, bounds, len(data)


def group_els(model, els):
    out = {}
    for g, el in zip(model.groups, els):
        out.setdefault(g, []).append(el)
    return out


def check_trio(model, els):
    errs = []
    groups = group_els(model, els)
    for sign in (1.0, -1.0):
        for g, ge in groups.items():
            for el in ge:
                for p in world_corners(el, sign):
                    if not (1 - EPS <= p[0] <= 15 + EPS and -EPS <= p[1] <= 10 + EPS and 1 - EPS <= p[2] <= 15 + EPS):
                        errs.append("trio %s '%s' leaves [1..15,0..10,1..15]: (%.2f, %.2f, %.2f)"
                                    % (g, el["name"], p[0], p[1], p[2]))
                        break
        names = sorted(groups)
        gap = 1e9
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                for a in groups[names[i]]:
                    ca = world_corners(a, sign)
                    for b in groups[names[j]]:
                        cb = world_corners(b, sign)
                        ya = (min(p[1] for p in ca), max(p[1] for p in ca))
                        yb = (min(p[1] for p in cb), max(p[1] for p in cb))
                        if min(ya[1], yb[1]) - max(ya[0], yb[0]) <= 1e-6:
                            continue
                        if rect_xz_overlap(ca, cb):
                            errs.append("trio interpenetration (%s) '%s' x '%s'" % (
                                "+" if sign > 0 else "-", a["name"], b["name"]))
                # clearance between present footprints (bodies + lids)
                gap = min(gap, footprint_gap(groups[names[i]], groups[names[j]], sign))
        if sign > 0:
            model.trio_gap = gap
    return errs


def footprint_gap(ga, gb, sign):
    """Smallest XZ distance between corner hulls of two presents (approx: min corner-to-edge distance)."""
    def hull_pts(ge):
        pts = []
        for el in ge:
            pts.extend((p[0], p[2]) for p in world_corners(el, sign))
        return pts

    def seg_dist(p, a, b):
        ax, az = b[0] - a[0], b[1] - a[1]
        L = ax * ax + az * az
        t = 0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * az) / L))
        return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * az)

    def convex(pts):
        pts = sorted(set((round(x, 5), round(z, 5)) for x, z in pts))

        def cross(o, a, b):
            return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
        lo, hi = [], []
        for p in pts:
            while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
                lo.pop()
            lo.append(p)
        for p in reversed(pts):
            while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
                hi.pop()
            hi.append(p)
        return lo[:-1] + hi[:-1]

    A, B = convex(hull_pts(ga)), convex(hull_pts(gb))
    d = 1e9
    for P, Q in ((A, B), (B, A)):
        for p in P:
            for k in range(len(Q)):
                d = min(d, seg_dist(p, Q[k], Q[(k + 1) % len(Q)]))
    return d


def check_stack(model, els):
    errs = []
    groups = group_els(model, els)
    bottom, top = groups["bottom"], groups["top"]
    lid = [e for e in bottom if e["name"] == "bottom lid"][0]
    lid_top = lid["to"][1]
    for sign in (1.0, -1.0):
        for el in top:
            for p in world_corners(el, sign):
                if p[1] < lid_top - EPS:
                    errs.append("stack top part '%s' sinks below the lower lid" % el["name"])
                    break
        tb = [e for e in top if e["name"] in ("top body", "top lid")]
        for el in tb:
            for p in world_corners(el, sign):
                if not (lid["from"][0] <= p[0] <= lid["to"][0] and lid["from"][2] <= p[2] <= lid["to"][2]):
                    errs.append("stack top box overhangs the lower lid at (%.2f, %.2f)" % (p[0], p[2]))
                    break
    return errs


# ======================================================================================
# Main
# ======================================================================================


def main():
    builders = (build_purple, build_kraft, build_stack, build_trio)
    failed = False
    print("BlimpCustoms premium gifts (gen_gifts_opus.py)")
    for b in builders:
        model, display = b()
        paths = write(model, display)
        errs, els, bounds, nbytes = validate(model, paths)
        if model.id == "gift_trio":
            errs += check_trio(model, els)
        if model.id == "gift_stack":
            errs += check_stack(model, els)
        rotated = sum(1 for e in els if e.get("rotation"))
        lo, hi = bounds[0]
        lo2, hi2 = bounds[1]
        status = "OK " if not errs else "ERR"
        print("  [%s] %-12s %3d cubes (%2d rotated) | png %5d B" % (status, model.id, len(els), rotated, nbytes))
        print("        rotated bounds x[%.2f..%.2f] y[%.2f..%.2f] z[%.2f..%.2f]"
              % (min(lo[0], lo2[0]), max(hi[0], hi2[0]), min(lo[1], lo2[1]), max(hi[1], hi2[1]),
                 min(lo[2], lo2[2]), max(hi[2], hi2[2])))
        if model.id == "gift_trio":
            for g, ge in group_els(model, els).items():
                (glo, ghi), _ = world_bounds(ge)
                print("        %-8s %2d cubes  x[%.2f..%.2f] y[%.2f..%.2f] z[%.2f..%.2f]"
                      % (g, len(ge), glo[0], ghi[0], glo[1], ghi[1], glo[2], ghi[2]))
            print("        min clearance between presents: %.2f" % getattr(model, "trio_gap", -1))
        for k in ("item", "model", "texture"):
            print("        %-7s %s" % (k, os.path.relpath(paths[k], ROOT)))
        for e in errs[:40]:
            print("        ERROR:", e)
        if len(errs) > 40:
            print("        ... %d more" % (len(errs) - 40))
        failed = failed or bool(errs)
    if failed:
        print("VALIDATION FAILED")
        sys.exit(1)
    print("All 4 gift models passed validation.")


if __name__ == "__main__":
    main()
