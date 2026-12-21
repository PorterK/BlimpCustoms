#!/usr/bin/env python3
"""Validates every BlimpCustoms resource pack item definition, model JSON, and PNG texture."""

import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / "resourcepack"
NS = PACK / "assets" / "blimpcustoms"

EXPECTED_ITEMS = [
    "christmas_tree",
    "holiday_wreath",
    "string_lights",
    "festive_snowman",
    "wreath_door",
    "gift_red",
    "gift_green",
    "gift_blue",
    "gift_gold",
    "gift_plaid",
    "gift_peppermint",
    "gift_purple",
    "gift_kraft",
    "gift_stack",
    "gift_trio",
]
VALID_ANGLES = {-45.0, -22.5, 0.0, 22.5, 45.0}
VALID_FACES = {"north", "south", "east", "west", "up", "down"}


EXTRA_MODELS = [
    ("string_lights_glow", "string_lights_glow"),
]


def collect_model_refs(node) -> list[str]:
    if not isinstance(node, dict):
        return []
    mtype = node.get("type")
    if mtype == "minecraft:model":
        ref = node.get("model")
        return [ref] if isinstance(ref, str) else []
    if mtype == "minecraft:composite":
        refs = []
        for sub in node.get("models", []):
            refs.extend(collect_model_refs(sub))
        return refs
    if mtype == "minecraft:select":
        refs = []
        for case in node.get("cases", []):
            refs.extend(collect_model_refs(case.get("model")))
        refs.extend(collect_model_refs(node.get("fallback")))
        return refs
    return []


def read_png_dimensions(path: Path):
    data = path.read_bytes()
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Invalid PNG signature")
    width, height = struct.unpack(">II", data[16:24])
    return width, height, len(data)


def validate():
    errors = []
    summary = []

    mcmeta = PACK / "pack.mcmeta"
    if not mcmeta.is_file():
        errors.append("Missing resourcepack/pack.mcmeta")
    else:
        json.loads(mcmeta.read_text(encoding="utf-8"))

    for item_id in EXPECTED_ITEMS:
        item_def = NS / "items" / f"{item_id}.json"
        model_path = NS / "models" / "item" / f"{item_id}.json"
        tex_path = NS / "textures" / "item" / f"{item_id}.png"

        for p in (item_def, model_path, tex_path):
            if not p.is_file():
                errors.append(f"[{item_id}] Missing file: {p.relative_to(ROOT)}")

        if not (item_def.is_file() and model_path.is_file() and tex_path.is_file()):
            continue

        # Validate item definition
        try:
            idef = json.loads(item_def.read_text(encoding="utf-8"))
            expected_model = f"blimpcustoms:item/{item_id}"
            refs = collect_model_refs(idef.get("model"))
            if expected_model not in refs:
                errors.append(f"[{item_id}] item def missing model ref {expected_model}: {refs}")
        except Exception as exc:
            errors.append(f"[{item_id}] Invalid item def JSON: {exc}")

        # Validate texture PNG
        try:
            w, h, nbytes = read_png_dimensions(tex_path)
            if w <= 0 or h <= 0 or (w & (w - 1)) != 0 or (h & (h - 1)) != 0:
                errors.append(f"[{item_id}] Texture dimensions must be power-of-two: {w}x{h}")
        except Exception as exc:
            errors.append(f"[{item_id}] Invalid PNG texture: {exc}")
            w, h, nbytes = 0, 0, 0

        # Validate model JSON
        try:
            model = json.loads(model_path.read_text(encoding="utf-8"))
            elements = model.get("elements", [])
            if not isinstance(elements, list) or len(elements) == 0:
                errors.append(f"[{item_id}] Model has no elements")
                continue

            min_xyz = [999.0, 999.0, 999.0]
            max_xyz = [-999.0, -999.0, -999.0]
            emissive_count = 0

            for idx, el in enumerate(elements):
                f = el.get("from")
                t = el.get("to")
                if not f or not t or len(f) != 3 or len(t) != 3:
                    errors.append(f"[{item_id}] element {idx}: invalid from/to")
                    continue
                for axis in range(3):
                    if f[axis] < -16.0 or t[axis] > 32.0:
                        errors.append(f"[{item_id}] element {idx}: axis {axis} out of [-16, 32]: {f[axis]}..{t[axis]}")
                    if f[axis] > t[axis]:
                        errors.append(f"[{item_id}] element {idx}: from > to on axis {axis}: {f[axis]} > {t[axis]}")
                    min_xyz[axis] = min(min_xyz[axis], f[axis])
                    max_xyz[axis] = max(max_xyz[axis], t[axis])

                rot = el.get("rotation")
                if rot is not None:
                    angle = float(rot.get("angle", 0.0))
                    if angle not in VALID_ANGLES:
                        errors.append(f"[{item_id}] element {idx}: non-standard rotation angle {angle}")
                    if rot.get("axis") not in ("x", "y", "z"):
                        errors.append(f"[{item_id}] element {idx}: invalid rotation axis {rot.get('axis')}")

                if el.get("shade") is False or el.get("light_emission", 0) > 0:
                    emissive_count += 1

                faces = el.get("faces", {})
                if not faces:
                    errors.append(f"[{item_id}] element {idx}: no faces")
                for fname, face in faces.items():
                    if fname not in VALID_FACES:
                        errors.append(f"[{item_id}] element {idx}: unknown face {fname}")
                    uv = face.get("uv")
                    if uv is not None:
                        if len(uv) != 4 or any(v < 0.0 or v > 16.0 for v in uv):
                            errors.append(f"[{item_id}] element {idx} face {fname}: UV out of [0,16]: {uv}")
                    if "texture" not in face:
                        errors.append(f"[{item_id}] element {idx} face {fname}: missing texture ref")

            summary.append(
                f"  OK  {item_id:16s} | {len(elements):3d} cubes ({emissive_count:2d} emissive) | "
                f"tex {w}x{h} ({nbytes:5d} B) | "
                f"bounds [{min_xyz[0]:.1f}..{max_xyz[0]:.1f}, {min_xyz[1]:.1f}..{max_xyz[1]:.1f}, {min_xyz[2]:.1f}..{max_xyz[2]:.1f}]"
            )
        except Exception as exc:
            errors.append(f"[{item_id}] Invalid model JSON: {exc}")

    for model_id, tex_id in EXTRA_MODELS:
        model_path = NS / "models" / "item" / f"{model_id}.json"
        tex_path = NS / "textures" / "item" / f"{tex_id}.png"
        if not model_path.is_file():
            errors.append(f"[{model_id}] Missing extra model: {model_path.relative_to(ROOT)}")
            continue
        if not tex_path.is_file():
            errors.append(f"[{model_id}] Missing extra texture: {tex_path.relative_to(ROOT)}")
            continue
        try:
            w, h, nbytes = read_png_dimensions(tex_path)
            if w <= 0 or h <= 0 or (w & (w - 1)) != 0 or (h & (h - 1)) != 0:
                errors.append(f"[{model_id}] Texture dimensions must be power-of-two: {w}x{h}")
            model = json.loads(model_path.read_text(encoding="utf-8"))
            elements = model.get("elements", [])
            if not elements:
                errors.append(f"[{model_id}] Extra model has no elements")
            for idx, el in enumerate(elements):
                f, t = el.get("from"), el.get("to")
                for axis in range(3):
                    if f[axis] < -16.0 or t[axis] > 32.0 or f[axis] > t[axis]:
                        errors.append(f"[{model_id}] element {idx}: invalid axis {axis}: {f[axis]}..{t[axis]}")
            summary.append(
                f"  OK  {model_id:16s} | {len(elements):3d} glow planes | tex {w}x{h} ({nbytes:5d} B)"
            )
        except Exception as exc:
            errors.append(f"[{model_id}] Invalid extra model/texture: {exc}")

    print("BlimpCustoms Resource Pack Validation:")
    for line in summary:
        print(line)

    if errors:
        print(f"\nFAILED with {len(errors)} error(s):")
        for e in errors:
            print("  ERROR:", e)
        sys.exit(1)

    print(f"\nALL {len(EXPECTED_ITEMS)} MODELS PASSED VALIDATION.")


if __name__ == "__main__":
    validate()
