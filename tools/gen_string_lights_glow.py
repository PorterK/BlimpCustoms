#!/usr/bin/env python3
"""Generates the translucent colored glow layer for BlimpCustoms Festive String Lights.

Produces:
  - resourcepack/assets/blimpcustoms/textures/item/string_lights_glow.png  (128x128 smooth RGBA)
  - resourcepack/assets/blimpcustoms/models/item/string_lights_glow.json   (wall-wash + 3D bulb bloom halos)
  - resourcepack/assets/blimpcustoms/items/string_lights.json              (select/composite item definition)
"""

import json
import math
import os
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NS = ROOT / "resourcepack" / "assets" / "blimpcustoms"
TEX = 128

# Exact 5 vintage C9 bulb positions & colors from tools/gen_models_opus.py (model space 0..16)
BULBS = [
    # (name, bx, by_glass_center, rgb_glow, rgb_core)
    ("red",   1.6,  9.95, (1.00, 0.08, 0.16), (1.00, 0.55, 0.58)),
    ("green", 4.8,  8.24, (0.05, 0.94, 0.28), (0.58, 1.00, 0.68)),
    ("amber", 8.0,  7.64, (1.00, 0.62, 0.04), (1.00, 0.88, 0.45)),
    ("blue",  11.2, 8.24, (0.08, 0.42, 1.00), (0.55, 0.78, 1.00)),
    ("white", 14.4, 9.95, (1.00, 0.84, 0.50), (1.00, 0.96, 0.82)),
]

# Wall-wash quad bounds in model space (z = 15.92 sits 0.08 texels proud of the wall at z = 16.0)
WASH_X0, WASH_X1 = -3.5, 19.5
WASH_Y0, WASH_Y1 = 0.0, 17.0
WASH_Z = 15.92


def clamp01(v: float) -> float:
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else v)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = clamp01((x - edge0) / (edge1 - edge0))
    return t * t * (3.0 - 2.0 * t)


def encode_png_rgba(w: int, h: int, pixels: bytearray) -> bytes:
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        start = y * stride
        raw.extend(pixels[start:start + stride])

    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")


def set_px(buf: bytearray, x: int, y: int, r: float, g: float, b: float, a: float) -> None:
    if a <= 0.002:
        return
    idx = (y * TEX + x) * 4
    buf[idx + 0] = int(round(clamp01(r) * 255))
    buf[idx + 1] = int(round(clamp01(g) * 255))
    buf[idx + 2] = int(round(clamp01(b) * 255))
    buf[idx + 3] = int(round(clamp01(a) * 255))


def build_texture() -> bytes:
    buf = bytearray(TEX * TEX * 4)

    # 1. Wall-wash light pool in top half: x=[0..127], y=[0..63]
    #    Projects 5 organic radial pools of vivid colored light onto the wall behind the strand.
    #    Falloff reaches ~0 well inside the quad bounds so there is never a rectangular seam.
    for py in range(64):
        my = WASH_Y1 - ((py + 0.5) / 64.0) * (WASH_Y1 - WASH_Y0)
        vy = smoothstep(WASH_Y0, WASH_Y0 + 1.2, my) * smoothstep(WASH_Y1, WASH_Y1 - 1.0, my)
        for px in range(128):
            mx = WASH_X0 + ((px + 0.5) / 128.0) * (WASH_X1 - WASH_X0)
            vx = smoothstep(WASH_X0, WASH_X0 + 1.2, mx) * smoothstep(WASH_X1, WASH_X1 - 1.2, mx)
            vignette = vx * vy
            if vignette <= 0.001:
                continue

            acc_r = acc_g = acc_b = acc_w = 0.0
            for _name, bx, by, rgb, core in BULBS:
                # Organic teardrop light pool slightly below each hanging bulb
                dx = (mx - bx) / 2.25
                dy = (my - (by - 0.35)) / 2.70
                r2 = dx * dx + dy * dy
                if r2 > 6.5:
                    continue
                tight = math.exp(-2.2 * r2)
                soft = math.exp(-0.85 * r2)
                w = 0.58 * tight + 0.42 * soft
                # Keep outer glow deeply saturated; warm core only right behind the bulb glass
                c_mix = 0.32 * math.exp(-3.6 * r2)
                cr = rgb[0] * (1.0 - c_mix) + core[0] * c_mix
                cg = rgb[1] * (1.0 - c_mix) + core[1] * c_mix
                cb = rgb[2] * (1.0 - c_mix) + core[2] * c_mix

                acc_r += cr * w
                acc_g += cg * w
                acc_b += cb * w
                acc_w += w

            if acc_w > 0.004:
                inv = 1.0 / acc_w
                nr, ng, nb = acc_r * inv, acc_g * inv, acc_b * inv
                intensity = 1.0 - math.exp(-1.10 * acc_w)
                # Subtle threshold curve so faint far-field alpha cleanly reaches 0
                alpha = 0.44 * (intensity ** 1.15) * vignette
                set_px(buf, px, py, nr, ng, nb, alpha)

    # 2. Five circular front bulb halos (24x24 each) at y=[64..87], x=i*24..i*24+23
    #    and gentler side-view halos (24x24 each) at y=[92..115], x=i*24..i*24+23
    for row_y, max_alpha in ((64, 0.48), (92, 0.28)):
        for i, (_name, _bx, _by, rgb, core) in enumerate(BULBS):
            ox = i * 24
            for ly in range(24):
                ny = ((ly + 0.5) / 12.0) - 1.0  # [-1, 1]
                for lx in range(24):
                    nx = ((lx + 0.5) / 12.0) - 1.0  # [-1, 1]
                    r = math.hypot(nx, ny)
                    if r >= 0.95:
                        continue
                    edge = smoothstep(0.95, 0.55, r)
                    falloff = (0.68 * math.exp(-4.6 * r * r) + 0.32 * math.exp(-1.8 * r * r)) * edge
                    core_mix = math.exp(-10.0 * r * r)
                    cr = rgb[0] * (1.0 - 0.50 * core_mix) + core[0] * (0.50 * core_mix)
                    cg = rgb[1] * (1.0 - 0.50 * core_mix) + core[1] * (0.50 * core_mix)
                    cb = rgb[2] * (1.0 - 0.50 * core_mix) + core[2] * (0.50 * core_mix)
                    set_px(buf, ox + lx, row_y + ly, cr, cg, cb, max_alpha * falloff)

    return encode_png_rgba(TEX, TEX, buf)


def uv_rect(x0: float, y0: float, x1: float, y1: float) -> list[float]:
    s = 16.0 / TEX
    return [round(x0 * s, 4), round(y0 * s, 4), round(x1 * s, 4), round(y1 * s, 4)]


def build_model_json() -> dict:
    elements = []

    # Wall-wash light pool plane right in front of the wall (facing outward / north)
    elements.append({
        "name": "wall_glow_wash",
        "from": [WASH_X0, WASH_Y0, WASH_Z],
        "to": [WASH_X1, WASH_Y1, WASH_Z],
        "shade": False,
        "light_emission": 15,
        "faces": {
            "north": {
                "uv": uv_rect(0, 0, 128, 64),
                "texture": "#glow",
            }
        },
    })

    # Per-bulb 3D radial colored halos (front plane + perpendicular side plane for oblique angles)
    for i, (name, bx, by, _rgb, _core) in enumerate(BULBS):
        front_uv = uv_rect(i * 24, 64, i * 24 + 24, 88)
        side_uv = uv_rect(i * 24, 92, i * 24 + 24, 116)

        # Front halo just in front of the bulb glass (z = 13.72, facing viewer)
        hw_f, hh_f = 1.85, 2.05
        elements.append({
            "name": f"bulb_{i}_{name}_halo_front",
            "from": [round(bx - hw_f, 4), round(by - hh_f, 4), 13.72],
            "to": [round(bx + hw_f, 4), round(by + hh_f, 4), 13.72],
            "shade": False,
            "light_emission": 15,
            "faces": {
                "north": {"uv": front_uv, "texture": "#glow"},
            },
        })

        # Side-angle halo plane perpendicular to the wall so lights glow even looking down a roofline
        hh_s = 1.9
        elements.append({
            "name": f"bulb_{i}_{name}_halo_side",
            "from": [round(bx, 4), round(by - hh_s, 4), 12.65],
            "to": [round(bx, 4), round(by + hh_s, 4), 15.85],
            "shade": False,
            "light_emission": 15,
            "faces": {
                "east": {"uv": side_uv, "texture": "#glow"},
                "west": {"uv": side_uv, "texture": "#glow"},
            },
        })

    # Match exact display transforms of string_lights.json so composite layers align 1:1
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

    return {
        "credit": "BlimpCustoms - colored translucent glow layer generated by tools/gen_string_lights_glow.py",
        "texture_size": [TEX, TEX],
        "textures": {
            "glow": "blimpcustoms:item/string_lights_glow",
            "particle": "blimpcustoms:item/string_lights",
        },
        "elements": elements,
        "display": display,
    }


def build_item_def() -> dict:
    """Renders the crisp opaque string lights everywhere, plus the translucent colored glow layer when placed."""
    return {
        "model": {
            "type": "minecraft:select",
            "property": "minecraft:display_context",
            "cases": [
                {
                    "when": "fixed",
                    "model": {
                        "type": "minecraft:composite",
                        "models": [
                            {
                                "type": "minecraft:model",
                                "model": "blimpcustoms:item/string_lights",
                            },
                            {
                                "type": "minecraft:model",
                                "model": "blimpcustoms:item/string_lights_glow",
                            },
                        ],
                    },
                }
            ],
            "fallback": {
                "type": "minecraft:model",
                "model": "blimpcustoms:item/string_lights",
            },
        }
    }


def main() -> None:
    tex_path = NS / "textures" / "item" / "string_lights_glow.png"
    model_path = NS / "models" / "item" / "string_lights_glow.json"
    item_path = NS / "items" / "string_lights.json"

    png = build_texture()
    tex_path.write_bytes(png)

    model_path.write_text(json.dumps(build_model_json(), indent=2) + "\n", encoding="utf-8")
    item_path.write_text(json.dumps(build_item_def(), indent=2) + "\n", encoding="utf-8")

    print(f"Wrote {tex_path.relative_to(ROOT)} ({len(png)} B)")
    print(f"Wrote {model_path.relative_to(ROOT)}")
    print(f"Wrote {item_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
