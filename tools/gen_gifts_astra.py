#!/usr/bin/env python3
"""Build and check the four BlimpCustoms gift models and their pixel atlases."""
import itertools
import json
import math
import random
import struct
import zlib
from pathlib import Path

PACK = Path(__file__).resolve().parents[1] / "resourcepack/assets/blimpcustoms"
FACES = ("north", "south", "west", "east", "up", "down")
ANGLES = {-45, -22.5, 0, 22.5, 45}
PNG = b"\x89PNG\r\n\x1a\n"
BLUE = "071944 0a2872 0b3999 114db8 1c60d1 3379e8 5caafa 99dfff".split()
ICE = "2c5597 4987c1 68a9dd 90ccf1 b3e6ff d5f5ff effaff ffffff".split()
SILVER = "324570 546e9b 809ec2 a2bdda c6d8ef e2efff f7fbff ffffff".split()
GOLD = "753707 a4520c c47c21 e7a940 f6c965 ffdf8c ffefb6 fff9dc".split()
BRASS = "652402 9e4604 d57604 f69f0a ffc732 ffe265 fff5a0 fffff3".split()
WINE = "30091d 520a24 700b28 8b1031 a8153a c22d4b da5262 ff9190".split()
RED = "600a21 890b23 ad0d24 d31229 ee2534 ff4950 ff8378 ffd3b8".split()
PINE = "061c26 082e30 094536 106045 227b50 46985b 83c573 c8e898".split()
JUTE = "693e27 925a30 b97e47 d09a5a e9bb7d f6d49b ffe6b8 fff5d8".split()
CREAM = "9f5546 c48161 dda078 edc197 f4d8b6 ffeacf fff7df fffff9".split()
# variant: paper, lid, ribbon, trim, seed
STYLES = {
    "blue": (BLUE, ICE, SILVER, SILVER, 122501),
    "gold": (GOLD, GOLD, WINE, BRASS, 122502),
    "plaid": (RED, RED, JUTE, JUTE, 122503),
    "peppermint": (CREAM, CREAM, RED, BRASS, 122504),
}


def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def tone(colors, n):
    return colors[min(7, max(0, n))]


def crystal(x, y):
    """Eight branches with split tips and blue negative space between the arms."""
    a, b = sorted((abs(x), abs(y)))
    if a == 0 and b <= 6 or (a, b) in ((1, 4), (2, 5), (2, 2), (3, 3), (4, 4)):
        return ICE[7 if b < 6 else 5]
    if (a, b) in ((1, 1), (3, 4)):
        return ICE[4]


def tartan(x, y, light):
    # Alternate the warp/weft at every crossing, including the thin overchecks.
    sett = [RED[2], RED[3], RED[3], RED[4], RED[3], RED[2], WINE[0],
            PINE[0], PINE[2], PINE[3], PINE[2], PINE[0], BLUE[0], WINE[0],
            RED[2], RED[3], RED[4], RED[3]]
    u, v = (x + 2) % 18, (y + 3) % 18
    if 9 in (u, v):
        return tone(GOLD, 3 + light + ((x + y) % 2))
    if 1 in (u, v):
        return tone(CREAM, 3 + light) if (x + y) % 2 else RED[5]
    c = sett[u if (x + y) % 4 < 2 else v]
    return bytes(min(255, max(0, i + light * 9)) for i in bytes.fromhex(c)).hex()


def damask(x, y):
    u, v = abs(x % 16 - 8), abs(y % 16 - 8)
    if u + v == 8 or (u, v) in ((0, 0), (0, 4), (1, 3), (2, 1), (3, 1), (3, 2)):
        return 2
    if u + v == 9 or (u, v) in ((1, 4), (2, 3), (3, 3), (0, 1), (1, 0)):
        return -1
    return 0


def candy(x, y):
    stripe = (x + y // 2) % 8
    return tone(RED if stripe < 4 else CREAM,
                (3 if stripe < 4 else 6) + (y in (1, 2)) - (y in (0, 6, 7)) - (y == 7))


class Atlas:
    def __init__(self, style):
        self.pixels = [bytearray(256) for _ in range(64)]
        self.tiles = {}
        base, lid, ribbon, trim, seed = STYLES[style]
        rng = random.Random(seed)

        def grain():
            return rng.choice((0, 0, 0, 0, 1, -1))

        def paper(x, y):
            if style == "peppermint":
                # A complete repeat on each of the eight narrow facets.
                d = (x + y // 2) % 16
                n = grain() - (y < 2) - (y > 30) - (x % 16 == 15)
                if d < 4 or d == 6:
                    return tone(RED, 4 + n + (d in (1, 2, 6)) - (d == 3))
                if d == 12:
                    return tone(PINE, 4 + n)
                return tone(CREAM, 6 + n - (d == 4))
            edge = (x == 1) - (x in (0, 39)) - (y < 2) - (y == 0) - (y >= 30)
            if style == "plaid":
                return tartan(x, y, edge + grain())
            if style == "gold":
                return tone(GOLD, 4 + edge + damask(x - 4, y) + grain()
                            - ((x + y // 3) % 24 < 6))
            flake = crystal(x % 20 - 10, y % 20 - 10)
            if flake:
                return flake
            if (x % 10, y % 10) in ((3, 3), (3, 7), (7, 3), (7, 7)) and x % 20 in (3, 17):
                return ICE[5 if x % 10 == y % 10 else 2]
            return tone(BLUE, 3 + edge + grain() + ((x + 2*y) % 15 == 1))

        def top(x, y):
            u, v = min(x, 31-x), min(y, 31-y)
            edge = min(u, v)
            if style == "plaid":
                return tartan(x, y, grain() + (edge == 0))
            if style == "peppermint":
                return tone(CREAM, 6 + grain() - ((x + y) % 8 == 0))
            if edge == 2 and u + v >= 7 or u + v == 7 and edge >= 2:
                return tone(trim, 3 + grain())
            if style == "blue":
                flake = crystal(u-9, v-9)
                if flake:
                    return flake
            return tone(lid, 4 + grain() + (edge == 0) + (damask(x, y) if style == "gold" else 0))

        def rim(x, y):
            if y in (0, 6, 7):
                return tone(trim, {0: 6, 6: 4, 7: 2}[y] + grain())
            if style == "plaid":
                return tartan(x, y, grain())
            if abs(x % 8 - 4) + abs(y - 3) <= 1:
                return tone(RED if style == "peppermint" else trim, 4 + (y == 2))
            return tone(lid, 4 + (style == "peppermint") + (y == 1) + grain())

        def fabric(bias):
            def paint(x, y):
                if style == "plaid":
                    braid = (x + y // 2) % 6
                    return tone(JUTE, [2, 4, 6, 6, 5, 4][braid] + bias + grain() - (y in (0, 7)))
                glint = (x + y // 3) % 16
                sheen = (glint in (2, 3, 4, 5)) + (glint == 3) - (glint in (10, 11, 12))
                if style == "gold":
                    sheen += grain()
                if style == "peppermint" and y in (0, 7):
                    return tone(BRASS, 4 + sheen)
                return tone(ribbon, [1, 5, 4, 3, 4, 3, 5, 2][y] + bias + sheen)
            return paint

        self.tile("paper", 0, 0, 40, 32, paper)
        self.tile("cap", 0, 32, 32, 32, top)
        self.tile("rim", 32, 32, 32, 8, rim)
        for j, material in enumerate(("band", "silk", "fold")):
            self.tile(material, 32, 40+8*j, 32, 8, fabric((0, 1, -1)[j]))
        self.tile("welt", 40, 0, 24, 8, lambda x, y:
                  tone(trim, [4, 6, 5, 4, 4, 3, 2, 1][y] + grain() + (x % 6 == 2)))
        self.tile("recess", 40, 8, 24, 8, lambda x, y:
                  tone(base, 1 + grain() + (y > 4) + (x % 6 == 1)))
        self.tile("hem", 40, 16, 24, 8, lambda x, y:
                  tone(ribbon, 4 + grain() + (y < 3) - (y > 4) + (x % 5 == 0)))

        def accent(x, y):
            if style == "plaid":
                return tone(PINE, 3 + ((x + abs(y-3)) % 3 == 0) + 2*(y == 3) - (y > 4))
            if style == "gold" and (x in (3, 4) and y >= 1 or x in (2, 5) and 2 <= y <= 4):
                return WINE[0]
            return tone(trim, 5 + (x < 3) - (y > 4) - (x > 5) + grain())

        self.tile("detail", 40, 24, 8, 8, accent)
        self.tile("gem", 48, 24, 8, 8, lambda x, y:
                  tone(RED if style == "plaid" else trim, 5 - (x+y)//4
                       + 3*(x in (1, 2) and y in (1, 2)) - (x == 7 or y == 7)))
        self.tile("tip", 56, 24, 8, 8, lambda x, y: tone(PINE, 4 + grain() + (y == 3)
                  - (y > 5)) if style == "plaid" else fabric(0)(x, y))
        if style == "peppermint":
            # Only 16 pixels of wrapping paper are needed per octagonal panel.
            self.tile("cane", 16, 0, 24, 8, candy)
            for i, color in enumerate((RED, CREAM)):
                self.tile(("cherry", "vanilla")[i], 16+i*8, 8, 8, 8,
                          lambda x, y: tone(color, 3+3*i+(y in (1, 2))-(y in (0, 6, 7))-(x==7)))
            self.tiles["paper"] = (0, 0, 16, 32)
        elif style == "blue":
            self.tiles["paper"] = (0, 0, 40, 20)

    def tile(self, name, x, y, w, h, paint):
        self.tiles[name] = (x, y, w, h)
        for j in range(h):
            for i in range(w):
                self.pixels[y+j][4*(x+i):4*(x+i+1)] = bytes.fromhex(paint(i, j) + "ff")

    def uv(self, name, length=None):
        x, y, w, h = self.tiles[name]
        if length is not None:
            n = min(w, max(4, round(4 * length)))
            x += (w - n) // 2
            w = n
        return [x/4, y/4, (x+w)/4, (y+h)/4]

    def png(self):
        raw = b"".join(b"\0" + row for row in self.pixels)
        return (PNG + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def display(style):
    def pose(rotation, height, scale, depth=0):
        return {"rotation": rotation, "translation": [0, height, depth], "scale": [scale]*3}

    rise, zoom = {"blue": (1.95, .79), "gold": (1.05, .83),
                  "plaid": (1.35, .82), "peppermint": (1.3, .89)}[style]
    return {
        "gui": pose([27, 149, 0], rise, zoom),
        "ground": pose([0, 0, 0], 2.5, .45),
        "fixed": pose([0, 180, 0], 0, 1),
        "thirdperson_righthand": pose([65, 140, 0], 3, .43, 1),
        "firstperson_righthand": pose([0, 145, 0], 1, .52),
        "head": pose([0, 0, 0], 12, .72),
    }


def world(point):
    return [round(a+b, 5) for a, b in zip(point, (8, 0, 8))]


class Gift:
    """Geometry is measured from the middle of the box at floor level."""
    def __init__(self, style):
        self.style = style
        self.name = "gift_" + style
        self.atlas = Atlas(style)
        self.elements = []
        path = "blimpcustoms:item/" + self.name
        self.item = {"model": {"type": "minecraft:model", "model": path}}
        self.model = {"texture_size": [64, 64], "textures": {"tex": path, "particle": path},
                      "display": display(style), "elements": self.elements}

    def block(self, name, center, size, tile, turn=None, along=None, overrides=None):
        faces = {}
        for side in FACES:
            material = (overrides or {}).get(side, tile)
            length = size["xyz".index(along)] if along else None
            face = {"uv": self.atlas.uv(material, length), "texture": "#tex"}
            if along == ("z" if side in ("up", "down") else "y"):
                face["rotation"] = 90
            faces[side] = face
        cube = {"name": name, "from": world(c-s/2 for c, s in zip(center, size)),
                "to": world(c+s/2 for c, s in zip(center, size)), "faces": faces}
        if turn and turn[1]:
            axis, angle, *pivot = turn
            cube["rotation"] = {"axis": axis, "angle": angle,
                                "origin": world(pivot[0] if pivot else center)}
        self.elements.append(cube)

    def strip(self, name, start, end, plane, width, thickness, tile, overlap=.12):
        """Join two points with a strip, using the closer axis to keep angles legal."""
        i, j = ("xyz".index(axis) for axis in plane)
        k = 3 - i - j
        u, v = end[i]-start[i], end[j]-start[j]
        assert start[k] == end[k]
        run = i if abs(u) >= abs(v) else j
        tilt = math.degrees(math.atan2(v, u)) - (90 if run == j else 0)
        tilt = (tilt + 90) % 180 - 90
        if (i + 1) % 3 != j:
            tilt = -tilt
        angle = round(tilt / 22.5) * 22.5
        assert abs(tilt - angle) < .01, (name, tilt)
        length = math.hypot(u, v)
        size = [thickness] * 3
        size[run], size[k] = length + overlap, width
        center = [(a+b)/2 for a, b in zip(start, end)]
        edges = dict.fromkeys((("east", "west"), ("up", "down"), ("north", "south"))[k], "hem")
        self.block(name, center, size, tile, ("xyz"[k], angle), "xyz"[run],
                   edges if tile in ("silk", "fold", "band") else None)


def box_layers(g, rx, rz, base, top):
    def layer(name, x, z, low, high, tile):
        g.block(name, (0, (high+low)/2, 0), (2*x, high-low, 2*z), tile,
                overrides={"up": "cap", "down": "cap"})

    layer("Wrapped parcel", rx, rz, 0, base, "paper")
    x, z = rx+.38, rz+.38
    layer("Lid shadow", x-.12, z-.12, base, base+.28, "recess")
    layer("Piped lid skirt", x, z, base+.28, top-.28, "rim")
    layer("Beveled lid crown", x-.14, z-.14, top-.28, top, "rim")
    if g.style == "gold":
        layer("Rolled foil foot", rx+.08, rz+.08, .09, .40, "welt")


def octagon(g, name, r, low, high, tile, cap):
    # Tangent rectangles end exactly at the octagon's vertices. A small step
    # between overlapping planes keeps both the crown and underside flicker-free.
    for n, (axis, angle) in enumerate((("x", 0), ("z", 0), ("x", 45), ("z", 45))):
        size = (2*r, high-low-.024*n, 2*r*math.tan(math.pi/8))
        g.block(name, (0, (high+low)/2, 0), size if axis == "x" else size[::-1],
                tile, ("y", angle), overrides={"up": cap, "down": cap})


def hatbox(g, base, top):
    octagon(g, "Peppermint panel", 4.75, 0, base+.05, "paper", "cap")
    octagon(g, "Ivory foot", 4.87, .04, .48, "rim", "cap")
    octagon(g, "Crimped lid lip", 5.17, base, base+.44, "welt", "cap")
    octagon(g, "Vanilla hatbox lid", 5.1, base+.35, top, "rim", "cap")
    # Continuous waist ribbon, each facet slightly wider than the substrate.
    for angle in (0, 45):
        for sign in (-1, 1):
            for axis in ("x", "z"):
                size = (4.18, 1.16, .28)
                center = (0, 4.36, sign * 4.87)
                g.block("Satin waist sash", center if axis == "x" else center[::-1],
                        size if axis == "x" else size[::-1], "band",
                        ("y", angle, (0, 0, 0)), axis)


def bands(g, rx, rz, base, top, width):
    offsets = (-.37, .37) if g.style == "plaid" else (0,)
    lip = .32 if g.style == "peppermint" else .38
    for off in offsets:
        for axis, radius in (("x", rx), ("z", rz)):
            lid = radius + lip
            for sign in (-1, 1):
                for label, depth, low, high in (("Parcel", radius, 0, base),
                                                 ("Lid", lid, base, top)):
                    center = (sign*(depth+.15), (low+high)/2, off)
                    size = (.30, high-low, width)
                    g.block(label+" tie", center if axis == "x" else center[::-1],
                            size if axis == "x" else size[::-1], "band", along="y")
            lift = .15 if axis == "x" else .20
            size = (2*lid+.6, .30, width)
            center = (0, top+lift, off)
            g.block("Crossing tie", center if axis == "x" else center[::-1],
                    size if axis == "x" else size[::-1], "band", along=axis)


def loop(g, top, axis, sign, radius, height, width, thickness, offset=0):
    """Pinch at the knot, sweep up to a crest, turn twice and fold back."""
    y = .61
    bevel = min(.65, (height-y)*.31)
    shoulder = radius - bevel
    rise = height - y
    # Intersect a 45 degree rise from the knot with a 22.5 degree shoulder.
    slope = math.tan(math.pi/8)
    bend = (rise - slope*(shoulder-.30))/(1-slope)
    assert .18 < bend < shoulder-.30
    path = [(.30, y), (.30+bend, y+bend), (shoulder, height),
            (radius, height-bevel), (radius, y+bevel), (shoulder, y), (.48, y)]

    def point(r, h):
        return (sign*r, top+h, offset) if axis == "x" else (offset, top+h, sign*r)

    for i, (a, b) in enumerate(zip(path, path[1:])):
        g.strip("Bow petal / fold "+str(i+1), point(*a), point(*b), axis+"y",
                width + .036*(i % 2), thickness, "silk" if i < 3 else "fold", thickness*.59)


def streamers(g, top, length, width, back=False):
    for sign in (-1, 1):
        end = length + sign*.34
        direction = 1 if back else -1
        turn = ("y", 45*sign, (0, top, 0))
        y = top+.24+.012*sign
        g.block("Bias-cut tail", (0, y, direction*(end+.52)/2),
                (width, .31, end-.52), "band", turn, "z")
        for side in (-1, 1):
            g.block("Forked tip", (side*.33*width, y, direction*(end+.29)),
                    (.34*width, .31, .58), "band" if g.style == "plaid" else "tip", turn, "z")


def knot(g, top, scale):
    def wrap(name, y, w, h, d, tile, along):
        g.block(name, (0, top+.30+y*scale, 0), (w*scale, h*scale, d*scale), tile, along=along)
    wrap("Gathered folds", .77, 2.55, 1.28, 1.8, "fold", "x")
    wrap("Rolled knot", .90, 1.52, 1.80, 2.11, "silk", "z")
    wrap("Cinch", .92, .78, 1.94, 2.23, "band", "z")


def rosette(g, top):
    streamers(g, top, 5.7, 1.26)
    streamers(g, top, 4.9, 1.15, True)
    for sign in (-1, 1):
        loop(g, top, "x", sign, 4.45, 2.73, 1.57, .35)
        loop(g, top, "z", sign, 3.43, 2.42, 1.34, .34)
        loop(g, top+.03, "x", sign, 2.87, 1.91, 1.04, .30)
    knot(g, top, 1.08)


def bells(g, top):
    for sign in (-1, 1):
        x, y, z = sign*.65, top+1.37+sign*.14, -1.49
        g.block("Bell hanger", (x*.78, y+.59, z+.21), (.30, .79, .38),
                "welt", ("z", sign*22.5), "y")
        g.block("Brass bell crown", (x, y+.31, z), (.85, .38, .84), "gem")
        g.block("Gleaming equator", (x, y, z), (1.13, .47, 1.12), "gem")
        g.block("Rolled bell lip", (x, y-.18, z), (1.21, .25, 1.2), "welt")
        g.block("Slotted bell", (x, y-.52, z), (1.01, .54, 1.03), "detail")


def sprig(g, top):
    # A spine and paired, progressively shorter shoots point towards the front corner.
    y = top+.59
    g.strip("Spruce stem", (0, y, -.35), (3.94, y, -4.29), "xz", .36, .36, "detail")
    for n, length in enumerate((2.48, 2.17, 1.86, 1.34, .83)):
        a = .7 + .67*n
        h = y+.02*n+.025
        start = (a, h, -a-.35)
        for dx, dz in ((length, 0), (0, -length)):
            end = (a+dx, h, -a-.35+dz)
            g.strip("Fir needles", start, end, "xz", .43 if dx else .39, .43 if n < 3 else .35,
                    "tip" if n > 2 else "detail")
    g.strip("Fresh spruce tip", (3.65, y+.04, -4), (4.47, y+.04, -4.82),
            "xz", .4, .47, "tip")
    for x, h, z in ((1.04, .57, -1.83), (1.87, .6, -1.46), (1.43, 1.21, -1.47)):
        g.block("Holly berry", (x, y+h, z), (.86, .86, .86), "gem")


def cane(g):
    # The staff leans 22.5 degrees. A polygonal crook continues in 45 degree steps.
    p = (-1.23, 2.02, -5.54)
    for n, angle in enumerate((67.5, 112.5, 157.5, 202.5, 247.5)):
        length = 5.43 if n == 0 else .94
        t = math.radians(angle)
        q = (p[0]+math.cos(t)*length, p[1]+math.sin(t)*length, p[2])
        g.strip("Candy cane staff" if n == 0 else "Curved peppermint hook",
                p, q, "xy", .73 + n*.012, .74,
                "cane" if n == 0 else "cherry" if n % 2 else "vanilla", .32)
        p = q
    g.block("Cane retaining loop", (-.26, 4.36, -5.52), (1.45, .65, 1.13),
            "band", ("z", -22.5), "x")
    g.block("Gold clasp", (-.26, 4.36, -6.13), (.57, .55, .28), "gem")


def build(style):
    g = Gift(style)
    rx, rz, base, top, width = {
        "blue": (6.25, 5, 5.05, 6.55, 1.67),
        "gold": (4.75, 4.75, 7.91, 9.62, 1.83),
        "plaid": (5.25, 5.25, 6.59, 8.08, .44),
        "peppermint": (4.75, 4.75, 7.21, 8.87, 1.16),
    }[style]
    if style == "peppermint":
        hatbox(g, base, top)
    else:
        box_layers(g, rx, rz, base, top)
    bands(g, rx, rz, base, top, width)
    if style == "blue":
        rosette(g, top)
    elif style == "gold":
        streamers(g, top, 5.54, 1.55)
        for sign in (-1, 1):
            loop(g, top, "x", sign, 4.42, 3.62, 2.13, .45)
            loop(g, top+.06, "x", sign, 3.11, 2.43, 1.73, .38)
        loop(g, top, "z", 1, 3.67, 2.91, 1.69, .42)
        knot(g, top, 1.21)
        bells(g, top)
    elif style == "plaid":
        streamers(g, top, 5.91, .91, True)
        for sign in (-1, 1):
            loop(g, top, "x", sign, 3.96, 3.14+sign*.14, .53, .42)
        knot(g, top, .76)
        sprig(g, top)
    else:
        streamers(g, top, 3.85, 1.17)
        for sign in (-1, 1):
            loop(g, top, "x", sign, 3.8, 3.07, 1.78, .4)
        loop(g, top, "z", 1, 3.12, 2.53, 1.18, .32)
        knot(g, top, 1.02)
        cane(g)
    return g


def rotated(point, rotation):
    if not rotation:
        return point
    i = "xyz".index(rotation["axis"])
    j, k = (i+1) % 3, (i+2) % 3
    p = list(point)
    a = math.radians(rotation["angle"])
    center = rotation["origin"]
    u, v = point[j]-center[j], point[k]-center[k]
    p[j] = center[j] + u*math.cos(a) - v*math.sin(a)
    p[k] = center[k] + u*math.sin(a) + v*math.cos(a)
    return p


def check_png(png, atlas):
    assert png[:8] == PNG
    pos = 8
    for tag in (b"IHDR", b"IDAT", b"IEND"):
        n, actual = struct.unpack_from(">I4s", png, pos)
        data = png[pos+8:pos+8+n]
        assert actual == tag and png[pos:pos+12+n] == chunk(tag, data)
        pos += n+12
        if tag == b"IHDR":
            assert struct.unpack(">IIBBBBB", data) == (64, 64, 8, 6, 0, 0, 0)
        elif tag == b"IDAT":
            raw = zlib.decompress(data)
            assert len(raw) == 64 * 257
            for y, row in enumerate(atlas.pixels):
                assert raw[y*257:(y+1)*257] == b"\0" + row
                assert row[3::4] == b"\xff"*64
        else:
            assert n == 0
    assert pos == len(png)
    for name, (x, y, w, h) in atlas.tiles.items():
        colors = {bytes(row[p:p+4]) for row in atlas.pixels[y:y+h] for p in range(4*x, 4*(x+w), 4)}
        assert len(colors) > 1, name


def validate(g, item, model, texture):
    check_png(texture, g.atlas)
    path = "blimpcustoms:item/" + g.name
    assert item == {"model": {"type": "minecraft:model", "model": path}}
    assert model["texture_size"] == [64, 64]
    assert model["textures"] == {"tex": path, "particle": path}
    assert set(model["display"]) >= {"gui", "ground", "fixed", "thirdperson_righthand",
                                     "firstperson_righthand", "head"}
    assert model["display"]["fixed"] == {"rotation": [0, 180, 0], "translation": [0, 0, 0],
                                         "scale": [1, 1, 1]}
    assert 40 <= len(model["elements"]) <= 75
    corners = []
    for cube in model["elements"]:
        lo, hi = cube["from"], cube["to"]
        assert len(lo) == len(hi) == 3
        assert all(-16 <= a < b <= 32 and b-a >= .25 for a, b in zip(lo, hi)), cube["name"]
        rot = cube.get("rotation")
        if rot:
            assert rot["axis"] in ("x", "y", "z") and rot["angle"] in ANGLES
            assert len(rot["origin"]) == 3
        corners.extend(rotated(p, rot) for p in itertools.product(*zip(lo, hi)))
        assert set(cube["faces"]) == set(FACES)
        for face in cube["faces"].values():
            a, b, c, d = face["uv"]
            assert 0 <= a < c <= 16 and 0 <= b < d <= 16
            assert face["texture"] == "#tex" and face.get("rotation", 0) in (0, 90, 180, 270)
    bounds = [(min(axis), max(axis)) for axis in zip(*corners)]
    assert bounds[1][0] == 0 and all(0 <= a < b <= 16 for a, b in bounds)
    return "  ".join(f"{label} [{a:.3f}, {b:.3f}]" for label, (a, b) in zip("XYZ", bounds))


def export(g):
    files = (PACK / "items" / (g.name + ".json"),
             PACK / "models/item" / (g.name + ".json"),
             PACK / "textures/item" / (g.name + ".png"))
    for path in files:
        path.parent.mkdir(exist_ok=True, parents=True)
    files[0].write_text(json.dumps(g.item, indent=2) + "\n", encoding="utf-8")
    files[1].write_text(json.dumps(g.model, indent=2) + "\n", encoding="utf-8")
    files[2].write_bytes(g.atlas.png())
    bounds = validate(g, json.loads(files[0].read_bytes()), json.loads(files[1].read_bytes()),
                      files[2].read_bytes())
    print(f"{g.name:16} OK  {len(g.elements)} cubes  64x64 RGBA  rotated {bounds}")


if __name__ == "__main__":
    for variant in STYLES:
        export(build(variant))
