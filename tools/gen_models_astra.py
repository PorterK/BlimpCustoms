#!/usr/bin/env python3
"""Generate the two wrapped gifts and the snowman. Run from any directory."""
import json
import math
import random
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "resourcepack/assets/blimpcustoms"
SIDES = ("north", "south", "east", "west", "up", "down")
ANGLES = (-45, -22.5, 0, 22.5, 45)
HEADER = b"\x89PNG\r\n\x1a\n"


def chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data)))


class Atlas:
    """Paint named pixel rectangles. Return UVs in the model's 16-unit space."""

    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.rows = [bytearray(64 * 4) for _ in range(64)]
        self.rects = {}

    def tile(self, name, x, y, w, h, paint):
        self.rects[name] = x, y, w, h
        for j in range(h):
            for i in range(w):
                c = paint(i, j)
                assert 0 <= i + x < 64 and 0 <= j + y < 64
                row, p = self.rows[j + y], 4 * (i + x)
                assert row[p + 3] == 0
                row[p:p + 4] = bytes.fromhex(c + "ff")

    def uv(self, name):
        x, y, w, h = self.rects[name]
        return [x / 4, y / 4, (x + w) / 4, (y + h) / 4]

    def png(self):
        data = b"".join(b"\0" + row for row in self.rows)
        return (HEADER + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(data, 9)) + chunk(b"IEND", b""))


def tone(palette, index):
    return palette[max(0, min(len(palette) - 1, index))]


GOLD = "873807 b9550d d57515 ee9821 fbb936 ffd65b ffe68a fff4bb".split()
RUBY = "520d25 791027 a60e2a c61731 e72c39 fb4850 ff7971 ffa79a".split()
LEAF = "073635 075144 08704b 14955a 43ba63 90d977".split()
CREAM = "8e857e b6ada1 d6ccc0 e4dfd1 f4efdd fff9e8 fffdf5 ffffff".split()


def holly_tiles(a, y):
    def leaf(x, v):
        if v == 3:
            return LEAF[5 if x % 3 else 4]
        return tone(LEAF, 3 - (v > 3) - (v in (0, 7)) + ((x + abs(v - 3)) % 4 == 0))

    def berry(x, v):
        return tone(RUBY, 5 - (x + v) // 4 - (x in (0, 7)) - (v in (0, 7))
                    + 2 * (x in (1, 2) and v in (1, 2)))

    a.tile("leaf", 48, y, 8, 8, leaf)
    a.tile("berry", 56, y, 8, 8, berry)


def gift_atlas(green):
    a = Atlas(225 if green else 1225)
    paper = ("022c29 044032 07523c 086446 0a6b4a 107952 299662 50ad6d" if green else
             "570b21 760c24 940d27 ac132b b91a30 c62436 d73a43 eb6051").split()
    lid = CREAM if green else paper

    def grain():
        return a.rng.choice((0, 0, 0, 0, 1, -1))

    def wrap(x, y):
        bevel = (x == 1) - (x in (0, 31)) - (y >= 34) - (y < 2) - (y == 0)
        if green:
            # Gold pinstripe, dark keyline, then peppermint twist.
            d = (x + y) % 16
            if d in (0, 1, 4, 5, 6, 7):
                p = GOLD if d < 2 else RUBY if d in (5, 6) else CREAM
                return tone(p, (3 if d in (1, 6) else 5) + bevel + grain())
            return tone(paper, 3 + bevel + grain() + (d == 10) - (d in (3, 8)))
        # Eight-point snow crystals in staggered lozenges.
        v = abs(y % 16 - 8)
        u = abs((x + (y // 16 % 2) * 8) % 16 - 8)
        if (min(u, v) == 0 and max(u, v) <= 4) or u == v <= 2:
            return tone(paper, 6 + bevel + (max(u, v) in (0, 4)))
        if (u, v) in ((1, 3), (3, 1)):
            return tone(paper, 5 + bevel)
        if u == 8 and v == 0:
            return GOLD[4]
        return tone(paper, 3 + bevel + grain() + (u + v == 6) - (u + v == 5))

    def top(x, y):
        edge = min(x, y, 31 - x, 31 - y)
        corner = min(x, 31 - x) + min(y, 31 - y)
        if edge == 2 and corner > 5 or corner == 5:
            return tone(GOLD, 4 + grain())
        return tone(lid, 4 + grain() + (edge == 0) + ((x + y) % 7 == 0))

    a.tile("paper", 0, 0, 32, 36, wrap)
    a.tile("top", 32, 0, 32, 32, top)
    a.tile("rim", 32, 32, 32, 6, lambda x, y:
           tone(GOLD if y == 4 else lid, [6, 4, 4, 4, 4, 2][y] + grain()))
    a.tile("shadow", 32, 38, 32, 2, lambda x, y: tone(paper, y + grain()))

    def satin(base):
        def pixel(x, y):
            # Woven selvages and two broad specular glints running across the silk.
            shine = (x + y // 3) % 16
            light = (shine in (3, 4, 5, 6)) + (shine == 4) - (shine in (11, 12))
            weave = ((x + y) % 4 == 0) - ((x - y) % 7 == 0)
            if green and y in (0, 7):
                return tone(CREAM, 3 + light + weave)
            return tone(RUBY if green else GOLD,
                        [2, 5, 4, 4, 4, 3, 5, 2][y] + base + light + weave)
        return pixel

    a.tile("ribbon", 0, 36, 32, 8, satin(0))
    a.tile("loop", 0, 44, 32, 8, satin(1))
    a.tile("fold", 0, 52, 32, 8, satin(-1))
    hem = satin(-1)
    a.tile("hem", 0, 60, 32, 4, lambda x, y: hem(x, y + 2))
    a.tile("knot", 32, 40, 16, 8, satin(0))
    a.tile("tip", 48, 40, 16, 8, satin(-1))

    # Crop small bends from the parent swatches to preserve the thread scale.
    for tile in ("ribbon", "loop", "fold", "hem", "tip", "knot"):
        x, y, w, h = a.rects[tile]
        for length in (4, 8, 12, 16, 20, 24):
            if length < w:
                a.rects[tile, length] = (x + (w-length)//2, y, length, h)

    def tag(x, y):
        if (x, y) in ((5, 6), (6, 6), (9, 6), (10, 6)) or 7 <= y <= 11 and abs(2*x-15) <= 23-2*y:
            return RUBY[4 if y < 10 else 3]
        if x in (7, 8) and y in (1, 2):
            return GOLD[1]
        return tone(CREAM, 5 + grain() - 2 * (min(x, y, 15-x, 15-y) == 0))

    a.tile("tag", 32, 48, 16, 16, lambda x, y: tag(15-x, 15-y))
    holly_tiles(a, 48)
    a.tile("trim", 48, 56, 16, 8, lambda x, y: tone(GOLD, 3 + grain() + (x + y) % 3))
    return a


def snow_atlas():
    a = Atlas(2412)
    snow = "84a6c6 9cbfd8 b4cfe2 c9e0ed dbeaf3 e8f4fa f5fbff ffffff".split()
    coal = "0c101c 151927 202637 2b3243 353e51 495568 67758c a2b3c3".split()
    bark = "331c20 482526 583226 73432c 895533 a06a40 ba8753".split()
    carrot = "a6350e cb4910 e86712 f98714 ff9f26 ffc24a ffe079".split()

    def grain():
        return a.rng.choice((0, 0, 0, 0, 0, -1, 1))

    def frost(w, h, light):
        def pixel(x, y):
            edge = min(x, w - 1 - x)
            n = light + grain() - (edge < 2) - (y == 0) - (y >= h-2) - (y == h-1)
            if (x + 3 * y) % 17 == 0 and y % 4 == 1:
                n += 2
            return tone(snow, n)
        return pixel

    a.tile("snow", 0, 0, 32, 16, frost(32, 16, 5))
    a.tile("powder", 0, 16, 32, 8, frost(32, 8, 6))
    a.tile("ice", 0, 24, 32, 8, frost(32, 8, 4))
    a.tile("face", 32, 0, 24, 16, frost(24, 16, 6))
    a.tile("edge", 56, 0, 8, 16, frost(8, 16, 5))
    a.tile("cap", 32, 16, 16, 16, frost(16, 16, 6))
    a.tile("base", 48, 16, 16, 16, frost(16, 16, 5))

    def plaid(x, y):
        warp, weft = x % 12, y % 8
        if warp == 3 or weft == 2:
            return tone(GOLD, 3 + (x + y) % 2 + (warp == 3 and weft == 2))
        check = (warp < 6) + (weft < 4)
        return tone(RUBY, 3 + check - (x + y) % 2 - (warp in (6, 10)) - (weft == 6))

    a.tile("plaid", 0, 32, 32, 8, plaid)
    a.tile("wool", 0, 40, 32, 8, lambda x, y: tone(RUBY, 3 + grain() + (x + y) % 2 - (y == 7)))
    a.tile("felt", 0, 48, 32, 16, lambda x, y:
           tone(coal, 2 + grain() + (4 <= x <= 8) - (x >= 27) + (y == 0)))
    a.tile("brim", 32, 32, 32, 4, lambda x, y: tone(coal, [4, 3, 2, 1][y] + grain()))
    a.tile("band", 32, 36, 32, 4, lambda x, y: tone(RUBY, [5, 4, 4, 2][y] + grain()))
    a.tile("wood", 32, 40, 24, 8, lambda x, y:
           tone(bark, 3 + grain() + (y in (1, 4)) - (y in (0, 7)) - ((x // 5 + y) % 4 == 1)))
    a.tile("carrot", 32, 48, 16, 8, lambda x, y:
           tone(carrot, 4 + grain() - y // 3 - (x in (3, 11) and y % 5 < 3)))
    a.tile("gold", 56, 40, 8, 8, lambda x, y: tone(GOLD, 3 + grain() + (x+y) % 2))
    holly_tiles(a, 48)
    a.tile("eye", 32, 56, 8, 8, lambda x, y:
           coal[7 if x in (1, 2) and y in (1, 2) else 1 + (y < 2) + (x == 0) + grain()])
    a.tile("coal", 40, 56, 8, 8, lambda x, y: tone(coal, 1 + grain() + (y < 2) + (x == 1)))
    a.tile("silk", 48, 56, 16, 8, lambda x, y: tone(coal, 3 + grain() - (y in (0, 7))))
    return a


def rounded(values):
    return [round(v, 5) for v in values]


def display(snow, tall):
    def transform(rotation, y, scale, z=0):
        return {"rotation": rotation, "translation": [0, y, z], "scale": [scale] * 3}

    return {
        "gui": transform([15, 156, 0] if snow else [27, 149, 0],
                         -2.4 if snow else (0 if tall else 1.1),
                         0.54 if snow else (0.78 if tall else 0.79)),
        "ground": transform([0, 0, 0], 2.5, 0.33 if snow else 0.45),
        "fixed": transform([0, 180, 0], 0, 1),
        "thirdperson_righthand": transform([65, 140, 0], 3, 0.31 if snow else 0.43, 1),
        "firstperson_righthand": transform([0, 145, 0], 1, 0.35 if snow else 0.52),
        "head": transform([0, 0, 0], 12, 0.55 if snow else 0.72)
    }


class Model:
    def __init__(self, name, atlas):
        self.name, self.atlas = name, atlas
        path = "blimpcustoms:item/" + name
        self.elements = []
        self.model = {
            "texture_size": [64, 64], "textures": {"tex": path, "particle": path},
            "display": display(name == "festive_snowman", name == "gift_green"),
            "elements": self.elements
        }
        self.item = {"model": {"type": "minecraft:model", "model": path}}

    def box(self, name, lo, hi, tile, rotation=None, overrides=None, along=None):
        faces = {}
        for side in SIDES:
            material = (overrides or {}).get(side, tile)
            if along is not None:
                axis = "xyz".index(along)
                length = max(4, 4 * round(hi[axis]-lo[axis]))
                if (material, length) in self.atlas.rects:
                    material = (material, length)
            face = {"uv": self.atlas.uv(material), "texture": "#tex"}
            # Keep the long axis of the woven texture parallel to the ribbon.
            vertical = "z" if side in ("up", "down") else "y"
            if along == vertical:
                face["rotation"] = 90
            faces[side] = face
        cube = {"name": name, "from": rounded(lo), "to": rounded(hi), "faces": faces}
        if rotation:
            axis, angle, origin = rotation
            cube["rotation"] = {"axis": axis, "angle": angle, "origin": rounded(origin)}
        self.elements.append(cube)

    def block(self, name, center, size, tile, **kwargs):
        half = [length / 2 for length in size]
        self.box(name, [c - d for c, d in zip(center, half)],
                 [c + d for c, d in zip(center, half)], tile, **kwargs)


def sprig(m, x, y, z, scale=1):
    for sign in (-1, 1):
        center = (x + sign * .64 * scale, y + .35 * scale, z)
        m.block("Holly leaf", center, [1.56 * scale, .63 * scale, .42], "leaf",
                rotation=("z", sign * (45 if sign == 1 else 22.5), center))
        m.block("Holly berry", (x + sign * .29 * scale, y + .12 * sign, z - .29),
                [.59 * scale, .59 * scale, .54], "berry")


def bow_loop(m, top, axis, sign, green):
    """Sweep rectangular strips around a six-segment open loop in a radial plane."""
    rise = (2.56 if green else 2.75) - (.43 if axis == "z" else 0)
    outer = (3.91 if green else 4.27) - (.29 if axis == "z" else 0)
    crest = .53 + rise
    points = [(.30, .53), (.30 + rise, crest), (outer - .68, crest),
              (outer, crest - .68), (outer, 1.18), (outer - .64, .54), (.91, .54)]
    for i, ((r1, y1), (r2, y2)) in enumerate(zip(points, points[1:])):
        radial = (r1 + r2) * .5 * sign
        along_x = axis == "x"
        center = (8 + (radial if along_x else 0), top + (y1 + y2) / 2,
                  8 + (0 if along_x else radial))
        length = math.hypot(r2 - r1, y2 - y1) + .16
        width = (1.31 if green else 1.52) + (i % 2) * .04
        if r1 == r2:
            size = [.37, length, width]
            along = "y"
            rot = None
        else:
            angle = round(math.degrees(math.atan((y2 - y1) / (r2 - r1)))) * sign
            size = [length, .37, width]
            along = axis
            rot = (("z", angle, center) if along_x else ("x", -angle, center)) if angle else None
        edges = ("north", "south") if along_x else ("east", "west")
        m.block(f"Bow loop {axis}{sign:+} fold {i+1}", center,
                size if along_x else size[::-1], "loop" if i < 3 else "fold",
                rotation=rot, along=along, overrides=dict.fromkeys(edges, 'hem'))


def gift(green):
    m = Model("gift_green" if green else "gift_red", gift_atlas(green))
    radius, top, width = (4, 13.2, 1.56) if green else (5, 10, 1.82)
    lid = radius + .5
    bottom = top - 1.65
    half = width / 2
    m.block("Wrapped box", (8, bottom/2, 8), [2*radius, bottom, 2*radius], "paper",
            overrides={"up": "top", "down": "top"})
    m.block("Recess below lid", (8, bottom + .175, 8), [2*lid-.26, .35, 2*lid-.26], "shadow")
    m.block("Overhanging lid", (8, top - .65, 8), [2*lid, 1.3, 2*lid], "rim",
            overrides={"up": "top", "down": "top"})

    for sign in (-1, 1):
        for depth, low, high, part in [(radius, 0, bottom, "Box"), (lid, bottom, top, "Lid")]:
            pos = 8 + sign * (depth + .15)
            m.block(part + " ribbon", (pos, (low+high)/2, 8), [.30, high-low, width],
                    "ribbon", along="y")
            m.block(part + " ribbon", (8, (low+high)/2, pos), [width, high-low, .30],
                    "ribbon", along="y")
        z = 8 + sign * (lid + .30 + half) / 2
        m.block("Lid ribbon return", (8, top+.15, z), [width, .30, lid+.30-half],
                "ribbon", along="z")
    m.block("Lid ribbon cross", (8, top+.15, 8), [2*lid+.60, .30, width], "ribbon", along="x")

    # Diagonal streamers fold over the two front corners. Stagger the cut ends.
    for sign in (-1, 1):
        corner = math.sqrt(2) * lid
        turn = ("y", 45 * sign, (8, top, 8))
        reach = corner + .32
        m.box("Bias-cut streamer", (7.32, top+.04, 8-reach), (8.68, top+.32, 7.15),
              "ribbon", rotation=turn, along="z")
        drop = (2.85 if green else 2.0) + .60 * sign
        m.box("Hanging streamer", (7.32, top-drop, 8-reach), (8.68, top+.04, 8-corner),
              "fold", rotation=turn, along="y")
        for dx in (-.48, .48):
            m.block("Swallowtail point", (8+dx, top-drop-.24, 8-corner-.16),
                    [.40, .48, .32], "tip", rotation=turn, along="y")

    for axis in ("x", "z"):
        for sign in (-1, 1):
            bow_loop(m, top, axis, sign, green)
    m.block("Pinched bow", (8, top+1.08, 8), [2.3, 1.38, 1.92], "knot", along="x")
    m.block("Rolled knot", (8, top+1.14, 8), [1.44, 1.68, 2.11], "loop", along="z")
    m.block("Knot ridge", (8, top+2.08, 8), [1.12, .27, 1.5], "knot", along="z")
    if green:
        sprig(m, 9.18, top+1.60, 6.89, 1.03)
    else:
        # The tie emerges from beneath the knot and leads to a heart-stamped card.
        turn = ("y", 22.5, (8, top, 8))
        m.box("Gift tag tie", (7.82, top+.34, 5.34), (8.18, top+.62, 7.4),
              "trim", rotation=turn, along="z")
        m.box("Ivory gift tag", (7.06, top+.33, 2.76), (8.94, top+.63, 5.34),
              "tag", rotation=turn)
    return m


def snowball(m, name, x, z, radius, low, high, step, face=False):
    """Stepped shoulders and inset corner returns give the snowballs soft profiles."""
    span, depth = radius * 2, radius * 2 - .36
    caps = {"up": "cap", "down": "base"}

    def course(label, y, h, inset, bevel, tile):
        width, length = span - inset*2, depth - inset*2
        m.block(name + label, (x, y, z), [width, h, length-2*bevel], tile,
                overrides=caps)
        for side in (-1, 1):
            front = "face" if face and side == -1 and not inset else tile
            m.block(name + label + " return", (x, y, z + side*(length-bevel)/2),
                    [width-2*bevel, h, bevel], tile,
                    overrides=dict(caps, west="edge", east="edge", north=front))

    # A narrow contact patch, two terraced shoulders and the full equator.
    bevel = .15 * span
    contact = step * .65
    if face:
        contact = 0
    else:
        for y, tile in ((low + contact/2, "ice"), (high - contact/2, "powder")):
            m.block(name + " cap", (x, y, z), [span-3.5, contact, depth-3.5],
                    tile, overrides=caps)
    course(" lower shoulder", low+contact+step/2, step, .79, bevel*.72, "ice")
    course(" belly", (low+high)/2, high-low-2*(step+contact), 0, bevel, "snow")
    course(" upper shoulder", high-contact-step/2, step, .79, bevel*.72, "powder")


def twig(m, sign):
    root = (8.15 + 3.9 * sign, 12.1 if sign > 0 else 11.86, 8.0)
    tilt = 22.5 * sign
    length = 5.55
    m.block("Spruce arm", (root[0]+sign*length/2, root[1], 8), [length, .69, .72],
            "wood", rotation=("z", tilt, root))
    elbow = (root[0]+sign*4.26, root[1]+1.76, 8)
    m.block("Upturned fork", (elbow[0], elbow[1]+.95, 8), [.47, 2.18, .49],
            "wood", rotation=("z", -tilt if sign > 0 else 0, elbow), along="y")
    m.block("Twig finger", (elbow[0]+sign*1.0, elbow[1]+.12, 8), [2.08, .44, .47],
            "wood", rotation=("z", -tilt if sign < 0 else 0, elbow))


def snowman():
    m = Model("festive_snowman", snow_atlas())
    # A scalloped footprint with a second shelf of fresh powder.
    m.block("Packed snow", (8, .53, 8), [14.4, 1.06, 10.1], "ice", overrides={"up": "cap"})
    for sign in (-1, 1):
        m.block("Mound edge", (8, .53, 8+sign*5.94), [10.75, 1.06, 1.78],
                "ice", overrides={"up": "cap"})
    m.block("Snow cushion", (8, 1.28, 8), [11.9, .44, 11.24], "powder",
            overrides={"up": "cap"})
    snowball(m, "Bottom", 8, 8, 5.68, 1.5, 9.05, 1.16)
    snowball(m, "Torso", 8.15, 8, 4.5, 8.94, 15.15, .68)
    snowball(m, "Head", 8, 7.75, 3.8, 15.10, 21.13, .72, True)
    for sign in (-1, 1):
        twig(m, sign)
    for i, y in enumerate([10.41, 11.81, 13.21]):
        center = (8.16, y, 3.53)
        m.block("Coal button", center, [.86, .82, .47], "coal",
                rotation=("z", (i-1)*22.5, center))

    # Two rolled courses, a front knot and a fringed knitted end.
    m.block("Scarf lower roll", (8.08, 14.51, 7.90), [8.87, 1.10, 8.65], "plaid")
    m.block("Scarf upper roll", (8.04, 15.37, 7.83), [8.55, .62, 8.35], "wool")
    m.block("Scarf knot", (5.87, 14.76, 3.71), [2.21, 1.65, 1.23], "plaid", along="y")
    m.block("Scarf tail", (5.78, 11.86, 3.41), [1.83, 4.46, .61], "plaid", along="y")
    m.block("Scarf hem", (5.78, 9.48, 3.41), [1.91, .30, .67], "gold")
    for i in range(4):
        length = .53 + .2 * (i % 2)
        m.block("Fringe", (5.09+i*.46, 9.33-length/2, 3.41), [.31, length, .47], "wool")

    for sign in (-1, 1):
        m.block("Coal eye", (8+sign*1.51, 18.92, 3.95), [.94, 1.04, .46], "eye")
    for i in range(-2, 3):
        center = (8+i*.86, 16.57 + .17*i*i, 4.015)
        m.block("Pebble smile", center, [.49, .45, .40], "coal",
                rotation=("z", i*22.5, center))
    m.block("Carrot", (8, 17.96, 3.42), [1.14, .96, 1.54], "carrot", along="z")
    m.block("Carrot tip", (8, 17.90, 1.99), [.64, .57, 1.32], "carrot", along="z")

    # Keep the brim above the eyes even in a slightly elevated inventory view.
    m.block("Broad felt brim", (8.13, 21.29, 7.73), [9.96, .66, 9.17],
            "brim", overrides={"up": "silk", "down": "felt"})
    m.block("Stovepipe", (8.13, 23.60, 7.73), [6.70, 3.96, 6.24], "felt")
    m.block("Silk hatband", (8.13, 22.24, 7.73), [6.97, 1.02, 6.53], "band")
    m.block("Hat piping", (8.13, 25.73, 7.73), [6.99, .30, 6.52],
            "brim", overrides={"up": "silk"})
    sprig(m, 10.22, 22.20, 4.37, 1.18)
    return m


def corners(cube):
    rot = cube.get("rotation")
    for mask in range(8):
        p = [cube["to" if mask & (1 << n) else "from"][n] for n in range(3)]
        if rot:
            axis = "xyz".index(rot["axis"])
            a, b = (axis+1) % 3, (axis+2) % 3
            origin = rot["origin"]
            angle = math.radians(rot["angle"])
            u, v = p[a]-origin[a], p[b]-origin[b]
            p[a] = origin[a] + u*math.cos(angle) - v*math.sin(angle)
            p[b] = origin[b] + u*math.sin(angle) + v*math.cos(angle)
        yield p


def validate_png(data):
    assert data.startswith(HEADER)
    pos, raw = len(HEADER), b""
    for kind in (b"IHDR", b"IDAT", b"IEND"):
        size = struct.unpack_from(">I", data, pos)[0]
        body = data[pos+8:pos+8+size]
        assert chunk(kind, body) == data[pos:pos+size+12]
        if kind == b"IHDR":
            assert struct.unpack(">IIBBBBB", body) == (64, 64, 8, 6, 0, 0, 0)
        if kind == b"IDAT":
            raw = zlib.decompress(body)
        pos += size + 12
    assert pos == len(data) and len(raw) == 64*257
    for i in range(0, len(raw), 257):
        assert raw[i] == 0 and raw[i+4:i+257:4] == b"\xff" * 64


def validate(name, item, model, png):
    validate_png(png)
    path = "blimpcustoms:item/" + name
    assert item == {"model": {"type": "minecraft:model", "model": path}}
    assert model["texture_size"] == [64, 64]
    assert model["textures"] == {"tex": path, "particle": path}
    assert {"gui", "ground", "fixed", "thirdperson_righthand", "firstperson_righthand",
            "head"} <= model["display"].keys()
    assert 35 <= len(model["elements"]) <= 85
    points = []
    for cube in model["elements"]:
        assert len(cube["from"]) == len(cube["to"]) == 3
        for low, high in zip(cube["from"], cube["to"]):
            assert -16 <= low < high <= 32 and high-low >= .25-1e-8, cube["name"]
        if "rotation" in cube:
            rot = cube["rotation"]
            assert rot["axis"] in ("x", "y", "z") and rot["angle"] in ANGLES
            assert len(rot["origin"]) == 3 and all(-16 <= p <= 32 for p in rot["origin"])
        assert set(cube["faces"]) == set(SIDES)
        for face in cube["faces"].values():
            u, v, s, t = face["uv"]
            assert 0 <= u < s <= 16 and 0 <= v < t <= 16
            assert face["texture"] == "#tex" and face.get("rotation", 0) in (0, 90, 180, 270)
        points.extend(corners(cube))
    lower = rounded(map(min, zip(*points)))
    upper = rounded(map(max, zip(*points)))
    assert min(lower) >= -16 and max(upper) <= 32 and lower[1] == 0
    heights = {"gift_red": (13, 14), "gift_green": (16, 17), "festive_snowman": (24, 26)}
    low, high = heights[name]
    assert low <= upper[1] <= high
    return lower, upper


def export(m):
    item = ROOT / "items" / (m.name + ".json")
    model = ROOT / "models/item" / (m.name + ".json")
    texture = ROOT / "textures/item" / (m.name + ".png")
    for path in (item, model, texture):
        path.parent.mkdir(parents=True, exist_ok=True)
    item.write_text(json.dumps(m.item, indent=2) + "\n", encoding="utf-8")
    model.write_text(json.dumps(m.model, indent=2) + "\n", encoding="utf-8")
    texture.write_bytes(m.atlas.png())
    lower, upper = validate(m.name, json.loads(item.read_text()), json.loads(model.read_text()),
                            texture.read_bytes())
    print(f"{m.name}: {len(m.elements)} cubes, rotated bounds {lower} to {upper}")
    print(item, model, texture, sep="\n")


if __name__ == "__main__":
    for asset in (gift(False), gift(True), snowman()):
        export(asset)
