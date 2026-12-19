#!/usr/bin/env node
/**
 * Builds a self-contained interactive 3D studio showcase HTML page by reading
 * all 15 Minecraft 26.4.1 JSON models and 64x64 pixel-art PNG textures directly
 * from resourcepack/assets/blimpcustoms/.
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const NS_DIR = path.join(ROOT, "resourcepack", "assets", "blimpcustoms");
const OUT_DIR = path.join(ROOT, "renders");

const CATALOG = [
  // Core Signature Decorations
  {
    id: "christmas_tree",
    section: "core",
    title: "Christmas Tree",
    subtitle: "Floor · Light 12",
    author: "Opus 5.5",
    placement: "floor",
    camYaw: 28,
    camPitch: 18,
    camZoom: 1.24,
  },
  {
    id: "wreath_door",
    section: "core",
    title: "Festive Wreath Door",
    subtitle: "Door 1×2 · Swings 90°",
    author: "Opus 5.5",
    placement: "door",
    camYaw: 24,
    camPitch: 10,
    camZoom: 1.36,
  },
  {
    id: "holiday_wreath",
    section: "core",
    title: "Holiday Wreath",
    subtitle: "Wall · Light 5",
    author: "Opus 5.5",
    placement: "wall",
    camYaw: 22,
    camPitch: 10,
    camZoom: 1.18,
  },
  {
    id: "string_lights",
    section: "core",
    title: "Festive String Lights",
    subtitle: "Wall · Tileable · L14",
    author: "Opus 5.5",
    placement: "wall",
    camYaw: 18,
    camPitch: 9,
    camZoom: 1.32,
  },
  {
    id: "festive_snowman",
    section: "core",
    title: "Festive Snowman",
    subtitle: "Floor · Top hat & scarf",
    author: "Astra 6.3",
    placement: "floor",
    camYaw: 26,
    camPitch: 15,
    camZoom: 1.24,
  },
  // 10 Random Painting-Style Gift Variants
  {
    id: "gift_red",
    section: "gift",
    title: "Crimson & Gold",
    subtitle: "Classic damask + tag",
    author: "Astra 6.3",
    placement: "floor",
    camYaw: 34,
    camPitch: 24,
    camZoom: 1.15,
  },
  {
    id: "gift_green",
    section: "gift",
    title: "Emerald Striped",
    subtitle: "Tall candy stripe + holly",
    author: "Astra 6.3",
    placement: "floor",
    camYaw: -32,
    camPitch: 22,
    camZoom: 1.15,
  },
  {
    id: "gift_blue",
    section: "gift",
    title: "Frosty Snowflake",
    subtitle: "Wide flat sweater box",
    author: "Astra 6.3",
    placement: "floor",
    camYaw: 30,
    camPitch: 26,
    camZoom: 1.16,
  },
  {
    id: "gift_gold",
    section: "gift",
    title: "Gilded Velvet",
    subtitle: "Gold brocade + bells",
    author: "Astra 6.3",
    placement: "floor",
    camYaw: -28,
    camPitch: 23,
    camZoom: 1.16,
  },
  {
    id: "gift_plaid",
    section: "gift",
    title: "Cabin Tartan",
    subtitle: "Twine bow + pine sprig",
    author: "Astra 6.3",
    placement: "floor",
    camYaw: 32,
    camPitch: 24,
    camZoom: 1.16,
  },
  {
    id: "gift_peppermint",
    section: "gift",
    title: "Peppermint Hatbox",
    subtitle: "Octagonal + candy cane",
    author: "Astra 6.3",
    placement: "floor",
    camYaw: -26,
    camPitch: 24,
    camZoom: 1.16,
  },
  {
    id: "gift_purple",
    section: "gift",
    title: "Sugarplum Star",
    subtitle: "Tall plum + rose-gold",
    author: "Opus 5.5",
    placement: "floor",
    camYaw: 152,
    camPitch: 20,
    camZoom: 1.18,
  },
  {
    id: "gift_kraft",
    section: "gift",
    title: "Nordic Kraft Parcel",
    subtitle: "Stitched kraft + pinecone",
    author: "Opus 5.5",
    placement: "floor",
    camYaw: -152,
    camPitch: 24,
    camZoom: 1.2,
  },
  {
    id: "gift_stack",
    section: "gift",
    title: "Double-Stacked",
    subtitle: "Navy base + angled red",
    author: "Opus 5.5",
    placement: "floor",
    camYaw: 154,
    camPitch: 21,
    camZoom: 1.2,
  },
  {
    id: "gift_trio",
    section: "gift",
    title: "Mini Gift Trio",
    subtitle: "Cluster of 3 petite wrapped presents for under the tree",
    author: "Opus 5.5",
    placement: "floor",
    wide: true,
    camYaw: 160,
    camPitch: 24,
    camZoom: 1.56,
  },
];

function loadModels() {
  return CATALOG.map((meta) => {
    const modelPath = path.join(NS_DIR, "models", "item", `${meta.id}.json`);
    const texPath = path.join(NS_DIR, "textures", "item", `${meta.id}.png`);
    const model = JSON.parse(fs.readFileSync(modelPath, "utf8"));
    const texBase64 = fs.readFileSync(texPath).toString("base64");
    const emissiveCount = (model.elements || []).filter(
      (e) => e.shade === false || (e.light_emission || 0) > 0
    ).length;
    return {
      ...meta,
      cubeCount: (model.elements || []).length,
      emissiveCount,
      model,
      texDataUrl: `data:image/png;base64,${texBase64}`,
    };
  });
}

function buildHtml(items) {
  const payload = JSON.stringify(items);
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>BlimpCustoms — 15 Custom 3D Models</title>
<style>
  * { box-sizing: border-box; }
  html, body {
    margin: 0;
    padding: 0;
    font-family: var(--font-sans, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif);
    color: var(--foreground, #e5e7eb);
  }
  .wrap {
    width: 100%;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .toolbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 9px 12px;
    background: var(--card, rgba(255,255,255,0.04));
    border: 1px solid var(--border, rgba(255,255,255,0.1));
    border-radius: var(--radius, 10px);
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
    font-weight: 600;
  }
  .brand-dot {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: #ef4444;
    box-shadow: 0 0 8px #ef4444;
  }
  .brand-sub {
    font-weight: 400;
    font-size: 11px;
    color: var(--muted-foreground, #9ca3af);
  }
  .controls {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
  }
  .btn {
    appearance: none;
    border: 1px solid var(--border, rgba(255,255,255,0.14));
    background: var(--secondary, rgba(255,255,255,0.06));
    color: var(--foreground, #f3f4f6);
    font-size: 11px;
    font-weight: 500;
    padding: 4px 9px;
    border-radius: 7px;
    cursor: pointer;
    transition: background 0.15s, border-color 0.15s;
  }
  .btn:hover { border-color: var(--ring, #60a5fa); }
  .btn.active {
    background: var(--primary, #dc2626);
    color: var(--primary-foreground, #ffffff);
    border-color: transparent;
  }
  .hero-card {
    background: var(--card, rgba(255,255,255,0.04));
    border: 1px solid var(--border, rgba(255,255,255,0.1));
    border-radius: var(--radius, 10px);
    padding: 10px;
    display: flex;
    flex-direction: column;
    gap: 7px;
  }
  .section-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 2px 2px 0;
  }
  .section-title {
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.01em;
  }
  .section-hint {
    font-size: 11px;
    color: var(--muted-foreground, #9ca3af);
  }
  .hero-stage {
    position: relative;
    width: 100%;
    height: 315px;
    border-radius: 8px;
    overflow: hidden;
    cursor: grab;
    user-select: none;
  }
  .hero-stage:active { cursor: grabbing; }
  .hero-stage canvas, .stage canvas {
    width: 100%;
    height: 100%;
    display: block;
    image-rendering: pixelated;
  }
  .grid-3 {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 10px;
  }
  @media (max-width: 560px) {
    .grid-3 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  }
  @media (max-width: 390px) {
    .grid-3 { grid-template-columns: 1fr; }
  }
  .card {
    background: var(--card, rgba(255,255,255,0.04));
    border: 1px solid var(--border, rgba(255,255,255,0.1));
    border-radius: var(--radius, 10px);
    padding: 8px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .card.wide {
    grid-column: 1 / -1;
  }
  .stage {
    position: relative;
    width: 100%;
    height: 168px;
    border-radius: 7px;
    overflow: hidden;
    cursor: grab;
    user-select: none;
  }
  .card.wide .stage {
    height: 176px;
  }
  .stage:active { cursor: grabbing; }
  .badge {
    position: absolute;
    top: 6px;
    right: 6px;
    font-size: 9.5px;
    font-weight: 600;
    padding: 2px 6px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.74);
    color: #f8fafc;
    border: 1px solid rgba(255,255,255,0.14);
    pointer-events: none;
  }
  .roll-btn {
    position: absolute;
    bottom: 6px;
    right: 6px;
    font-size: 10px;
    font-weight: 600;
    padding: 3px 8px;
    border-radius: 6px;
    border: 1px solid rgba(255,255,255,0.22);
    background: rgba(220, 38, 38, 0.88);
    color: #fff;
    cursor: pointer;
  }
  .roll-btn:hover { background: rgba(239, 68, 68, 0.96); }
  .tex-thumb {
    position: absolute;
    bottom: 6px;
    left: 6px;
    width: 28px;
    height: 28px;
    border-radius: 4px;
    border: 1px solid rgba(255,255,255,0.22);
    background: rgba(15, 23, 42, 0.65);
    image-rendering: pixelated;
    pointer-events: none;
  }
  .meta {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 5px;
  }
  .meta-left { min-width: 0; }
  .name {
    font-size: 12px;
    font-weight: 600;
    line-height: 1.2;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .sub {
    font-size: 10.5px;
    color: var(--muted-foreground, #9ca3af);
    line-height: 1.25;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .pill {
    font-family: var(--font-mono, ui-monospace, SFMono-Regular, monospace);
    font-size: 9.5px;
    padding: 2px 5px;
    border-radius: 5px;
    background: var(--secondary, rgba(255,255,255,0.08));
    color: var(--secondary-foreground, #d1d5db);
    white-space: nowrap;
  }
</style>
</head>
<body>
<div class="wrap">
  <div class="toolbar">
    <div class="brand">
      <span class="brand-dot"></span>
      <span>BlimpCustoms · 15 Custom 3D Models</span>
      <span class="brand-sub">5 decorations + 10 random painting-style gifts</span>
    </div>
    <div class="controls">
      <button class="btn active" id="mode-night">Cozy Night</button>
      <button class="btn" id="mode-day">Winter Day</button>
      <button class="btn" id="angle-front">Front</button>
      <button class="btn active" id="angle-hero">3/4 Hero</button>
      <button class="btn" id="angle-back">Back</button>
      <button class="btn" id="toggle-spin">Spin</button>
    </div>
  </div>

  <div class="hero-card">
    <div class="section-head">
      <div class="section-title">Combined Festive Cabin Diorama (In-Game Scale)</div>
      <div class="section-hint">Drag any preview to orbit 360°</div>
    </div>
    <div class="hero-stage" id="hero-stage">
      <canvas id="hero-canvas"></canvas>
    </div>
  </div>

  <div class="section-head">
    <div class="section-title">Signature Decorations &amp; Random Gift Roller</div>
    <div class="section-hint">Wreath Door opens 90° · Christmas Gift picks 1 of 10 styles on placement</div>
  </div>
  <div class="grid-3" id="core-grid"></div>

  <div class="section-head">
    <div class="section-title">All 10 Random Gift Styles (Painting-Style Placement)</div>
    <div class="section-hint">Break to drop stackable Christmas Gift · right-click to wrap an item inside</div>
  </div>
  <div class="grid-3" id="gift-grid"></div>
</div>

<script>
const ITEMS = ${payload};
const state = { night: true, spin: false, preset: "hero" };

function rotatePoint(p, origin, axis, angleDeg) {
  if (!angleDeg) return p;
  const rad = (angleDeg * Math.PI) / 180;
  const c = Math.cos(rad);
  const s = Math.sin(rad);
  const x = p[0] - origin[0];
  const y = p[1] - origin[1];
  const z = p[2] - origin[2];
  let rx = x, ry = y, rz = z;
  if (axis === "x") {
    ry = y * c - z * s;
    rz = y * s + z * c;
  } else if (axis === "y") {
    rx = x * c + z * s;
    rz = -x * s + z * c;
  } else if (axis === "z") {
    rx = x * c - y * s;
    ry = x * s + y * c;
  }
  return [rx + origin[0], ry + origin[1], rz + origin[2]];
}

function rotateNormal(n, axis, angleDeg) {
  return rotatePoint(n, [0, 0, 0], axis, angleDeg);
}

function faceQuad(f, t, dir, uv, faceRot) {
  const [x1, y1, z1] = f;
  const [x2, y2, z2] = t;
  let verts, normal;
  switch (dir) {
    case "north":
      verts = [[x2, y2, z1], [x1, y2, z1], [x1, y1, z1], [x2, y1, z1]];
      normal = [0, 0, -1];
      break;
    case "south":
      verts = [[x1, y2, z2], [x2, y2, z2], [x2, y1, z2], [x1, y1, z2]];
      normal = [0, 0, 1];
      break;
    case "east":
      verts = [[x2, y2, z2], [x2, y2, z1], [x2, y1, z1], [x2, y1, z2]];
      normal = [1, 0, 0];
      break;
    case "west":
      verts = [[x1, y2, z1], [x1, y2, z2], [x1, y1, z2], [x1, y1, z1]];
      normal = [-1, 0, 0];
      break;
    case "up":
      verts = [[x1, y2, z1], [x2, y2, z1], [x2, y2, z2], [x1, y2, z2]];
      normal = [0, 1, 0];
      break;
    case "down":
      verts = [[x1, y1, z2], [x2, y1, z2], [x2, y1, z1], [x1, y1, z1]];
      normal = [0, -1, 0];
      break;
    default:
      return null;
  }
  const [u1, v1, u2, v2] = uv || [0, 0, 16, 16];
  let uvs = [[u1, v1], [u2, v1], [u2, v2], [u1, v2]];
  const steps = (((faceRot || 0) / 90) % 4 + 4) % 4;
  for (let i = 0; i < steps; i++) {
    uvs = [uvs[3], uvs[0], uvs[1], uvs[2]];
  }
  return { verts, uvs, normal };
}

function buildTriangles(model, tex, transform = null) {
  const tris = [];
  let minX = Infinity, minY = Infinity, minZ = Infinity;
  let maxX = -Infinity, maxY = -Infinity, maxZ = -Infinity;

  const xform = (v) => {
    let p = v;
    if (transform) {
      if (transform.rotY) p = rotatePoint(p, [8, 0, 8], "y", transform.rotY);
      const s = transform.scale ?? 1;
      const ox = transform.offset ? transform.offset[0] : 0;
      const oy = transform.offset ? transform.offset[1] : 0;
      const oz = transform.offset ? transform.offset[2] : 0;
      p = [(p[0] - 8) * s + ox, p[1] * s + oy, (p[2] - 8) * s + oz];
    }
    if (p[0] < minX) minX = p[0];
    if (p[1] < minY) minY = p[1];
    if (p[2] < minZ) minZ = p[2];
    if (p[0] > maxX) maxX = p[0];
    if (p[1] > maxY) maxY = p[1];
    if (p[2] > maxZ) maxZ = p[2];
    return p;
  };

  for (const el of model.elements || []) {
    const emissive = el.shade === false || (el.light_emission || 0) > 0;
    const rot = el.rotation;
    for (const [dir, face] of Object.entries(el.faces || {})) {
      const quad = faceQuad(el.from, el.to, dir, face.uv, face.rotation);
      if (!quad) continue;
      let verts = quad.verts;
      let normal = quad.normal;
      if (rot && rot.angle) {
        verts = verts.map((v) => rotatePoint(v, rot.origin, rot.axis, rot.angle));
        normal = rotateNormal(normal, rot.axis, rot.angle);
      }
      if (transform && transform.rotY) {
        normal = rotateNormal(normal, "y", transform.rotY);
      }
      const tv = verts.map(xform);
      const u = quad.uvs;
      tris.push({ v0: tv[0], v1: tv[1], v2: tv[2], uv0: u[0], uv1: u[1], uv2: u[2], n: normal, tex, emissive });
      tris.push({ v0: tv[0], v1: tv[2], v2: tv[3], uv0: u[0], uv1: u[2], uv2: u[3], n: normal, tex, emissive });
    }
  }
  return { tris, bounds: { minX, minY, minZ, maxX, maxY, maxZ } };
}

function makeSolidBoxTris(from, to, colorRGB) {
  const fakeTex = { w: 1, h: 1, data: new Uint8ClampedArray([colorRGB[0], colorRGB[1], colorRGB[2], 255]), solid: true };
  const dirs = ["north", "south", "east", "west", "up", "down"];
  const tris = [];
  for (const dir of dirs) {
    const q = faceQuad(from, to, dir, [0, 0, 16, 16], 0);
    tris.push({ v0: q.verts[0], v1: q.verts[1], v2: q.verts[2], uv0: q.uvs[0], uv1: q.uvs[1], uv2: q.uvs[2], n: q.normal, tex: fakeTex, emissive: false });
    tris.push({ v0: q.verts[0], v1: q.verts[2], v2: q.verts[3], uv0: q.uvs[0], uv1: q.uvs[2], uv2: q.uvs[3], n: q.normal, tex: fakeTex, emissive: false });
  }
  return tris;
}

function renderScene(canvas, tris, center, radius, yawDeg, pitchDeg, zoom, nightMode, bgStyle) {
  const W = canvas.width;
  const H = canvas.height;
  const ctx = canvas.getContext("2d");
  const img = ctx.createImageData(W, H);
  const px = img.data;
  const zbuf = new Float32Array(W * H);
  zbuf.fill(Infinity);
  const glowR = new Float32Array(W * H);
  const glowG = new Float32Array(W * H);
  const glowB = new Float32Array(W * H);

  for (let y = 0; y < H; y++) {
    const t = y / (H - 1);
    let r, g, b;
    if (nightMode) {
      r = Math.round(13 + t * 14);
      g = Math.round(20 + t * 17);
      b = Math.round(38 + t * 22);
    } else {
      r = Math.round(186 + t * 44);
      g = Math.round(215 + t * 28);
      b = Math.round(240 + t * 13);
    }
    for (let x = 0; x < W; x++) {
      const i = (y * W + x) * 4;
      px[i] = r; px[i + 1] = g; px[i + 2] = b; px[i + 3] = 255;
    }
  }

  let seed = bgStyle === "hero" ? 918273 : 12345;
  const rand = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
  const flakes = bgStyle === "hero" ? 48 : 16;
  for (let f = 0; f < flakes; f++) {
    const fx = Math.floor(rand() * W);
    const fy = Math.floor(rand() * H * 0.85);
    const a = nightMode ? 0.25 + rand() * 0.45 : 0.35 + rand() * 0.45;
    const sz = rand() > 0.75 ? 2 : 1;
    for (let dy = 0; dy < sz; dy++) {
      for (let dx = 0; dx < sz; dx++) {
        const xx = fx + dx, yy = fy + dy;
        if (xx < W && yy < H) {
          const idx = (yy * W + xx) * 4;
          px[idx] = Math.min(255, Math.round(px[idx] * (1 - a) + 255 * a));
          px[idx + 1] = Math.min(255, Math.round(px[idx + 1] * (1 - a) + 255 * a));
          px[idx + 2] = Math.min(255, Math.round(px[idx + 2] * (1 - a) + 255 * a));
        }
      }
    }
  }

  const yaw = (yawDeg * Math.PI) / 180;
  const pitch = (pitchDeg * Math.PI) / 180;
  const dist = (radius * 2.95) / (zoom || 1);
  const camX = center[0] + dist * Math.sin(yaw) * Math.cos(pitch);
  const camY = center[1] + dist * Math.sin(pitch);
  const camZ = center[2] - dist * Math.cos(yaw) * Math.cos(pitch);

  let fx = center[0] - camX, fy = center[1] - camY, fz = center[2] - camZ;
  const fl = Math.hypot(fx, fy, fz) || 1;
  fx /= fl; fy /= fl; fz /= fl;

  let rx = fz, ry = 0, rz = -fx;
  const rl = Math.hypot(rx, ry, rz) || 1;
  rx /= rl; ry /= rl; rz /= rl;

  const ux = fy * rz - fz * ry;
  const uy = fz * rx - fx * rz;
  const uz = fx * ry - fy * rx;

  const fovScale = Math.min(W, H) * 1.18;
  const cx = W * 0.5;
  const cy = H * 0.52;

  const lx = 0.42, ly = 0.78, lz = -0.46;
  const ll = Math.hypot(lx, ly, lz);
  const ldx = lx / ll, ldy = ly / ll, ldz = lz / ll;

  const project = (v) => {
    const dx = v[0] - camX, dy = v[1] - camY, dz = v[2] - camZ;
    const cz = dx * fx + dy * fy + dz * fz;
    if (cz <= 0.5) return null;
    const invZ = 1 / cz;
    const sx = cx + (dx * rx + dy * ry + dz * rz) * fovScale * invZ;
    const sy = cy - (dx * ux + dy * uy + dz * uz) * fovScale * invZ;
    return [sx, sy, cz, invZ];
  };

  const emissiveSpots = [];

  for (let ti = 0; ti < tris.length; ti++) {
    const tri = tris[ti];
    const vx = tri.v0[0] - camX, vy = tri.v0[1] - camY, vz = tri.v0[2] - camZ;
    if (vx * tri.n[0] + vy * tri.n[1] + vz * tri.n[2] > 0.001) continue;

    const p0 = project(tri.v0), p1 = project(tri.v1), p2 = project(tri.v2);
    if (!p0 || !p1 || !p2) continue;

    const minX = Math.max(0, Math.floor(Math.min(p0[0], p1[0], p2[0])));
    const maxX = Math.min(W - 1, Math.ceil(Math.max(p0[0], p1[0], p2[0])));
    const minY = Math.max(0, Math.floor(Math.min(p0[1], p1[1], p2[1])));
    const maxY = Math.min(H - 1, Math.ceil(Math.max(p0[1], p1[1], p2[1])));
    if (minX > maxX || minY > maxY) continue;

    const area = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p2[0] - p0[0]) * (p1[1] - p0[1]);
    if (Math.abs(area) < 0.001) continue;
    const invArea = 1 / area;

    let shadeR, shadeG, shadeB;
    if (tri.emissive) {
      const boost = nightMode ? 1.24 : 1.06;
      shadeR = boost; shadeG = boost; shadeB = boost;
    } else {
      const ndotl = Math.max(0, tri.n[0] * ldx + tri.n[1] * ldy + tri.n[2] * ldz);
      const upBias = 0.5 + 0.5 * tri.n[1];
      if (nightMode) {
        const base = 0.44 + 0.38 * ndotl + 0.14 * upBias;
        shadeR = base * 0.96; shadeG = base * 0.98; shadeB = base * 1.08;
      } else {
        const base = 0.56 + 0.34 * ndotl + 0.12 * upBias;
        shadeR = base * 1.02; shadeG = base * 1.01; shadeB = base * 0.98;
      }
    }

    const tex = tri.tex;
    const tw = tex.w, th = tex.h, tdata = tex.data;
    const u0z = tri.uv0[0] * p0[3], v0z = tri.uv0[1] * p0[3];
    const u1z = tri.uv1[0] * p1[3], v1z = tri.uv1[1] * p1[3];
    const u2z = tri.uv2[0] * p2[3], v2z = tri.uv2[1] * p2[3];
    let emSumX = 0, emSumY = 0, emCount = 0, emR = 0, emG = 0, emB = 0;

    for (let y = minY; y <= maxY; y++) {
      const py = y + 0.5;
      for (let x = minX; x <= maxX; x++) {
        const pxC = x + 0.5;
        const w0 = ((p1[0] - pxC) * (p2[1] - py) - (p2[0] - pxC) * (p1[1] - py)) * invArea;
        const w1 = ((p2[0] - pxC) * (p0[1] - py) - (p0[0] - pxC) * (p2[1] - py)) * invArea;
        const w2 = 1 - w0 - w1;
        if (w0 < -0.0005 || w1 < -0.0005 || w2 < -0.0005) continue;

        const invZ = w0 * p0[3] + w1 * p1[3] + w2 * p2[3];
        const depth = 1 / invZ;
        const idx = y * W + x;
        if (depth >= zbuf[idx]) continue;

        let cr, cg, cb, ca;
        if (tex.solid) {
          cr = tdata[0]; cg = tdata[1]; cb = tdata[2]; ca = 255;
        } else {
          const u = (w0 * u0z + w1 * u1z + w2 * u2z) * depth;
          const v = (w0 * v0z + w1 * v1z + w2 * v2z) * depth;
          const tx = Math.max(0, Math.min(tw - 1, Math.floor((u / 16) * tw)));
          const ty = Math.max(0, Math.min(th - 1, Math.floor((v / 16) * th)));
          const ti4 = (ty * tw + tx) * 4;
          cr = tdata[ti4]; cg = tdata[ti4 + 1]; cb = tdata[ti4 + 2]; ca = tdata[ti4 + 3];
          if (ca < 128) continue;
        }

        zbuf[idx] = depth;
        const o4 = idx * 4;
        px[o4] = Math.min(255, Math.round(cr * shadeR));
        px[o4 + 1] = Math.min(255, Math.round(cg * shadeG));
        px[o4 + 2] = Math.min(255, Math.round(cb * shadeB));
        px[o4 + 3] = 255;

        if (tri.emissive && nightMode) {
          emSumX += x; emSumY += y; emCount++;
          emR += cr; emG += cg; emB += cb;
        }
      }
    }

    if (emCount > 0) {
      emissiveSpots.push([
        emSumX / emCount, emSumY / emCount,
        emR / emCount, emG / emCount, emB / emCount,
        Math.min(16, 5 + Math.sqrt(emCount) * 1.1),
      ]);
    }
  }

  if (nightMode && emissiveSpots.length > 0) {
    for (const [gx, gy, r, g, b, rad] of emissiveSpots) {
      const rInt = Math.ceil(rad);
      const x0 = Math.max(0, Math.floor(gx - rInt));
      const x1 = Math.min(W - 1, Math.ceil(gx + rInt));
      const y0 = Math.max(0, Math.floor(gy - rInt));
      const y1 = Math.min(H - 1, Math.ceil(gy + rInt));
      const invR = 1 / rad;
      for (let y = y0; y <= y1; y++) {
        for (let x = x0; x <= x1; x++) {
          const d = Math.hypot(x - gx, y - gy) * invR;
          if (d >= 1) continue;
          const falloff = (1 - d) * (1 - d) * 0.21;
          const idx = y * W + x;
          glowR[idx] += r * falloff;
          glowG[idx] += g * falloff;
          glowB[idx] += b * falloff;
        }
      }
    }
    for (let i = 0; i < W * H; i++) {
      if (glowR[i] > 0.5 || glowG[i] > 0.5 || glowB[i] > 0.5) {
        const o4 = i * 4;
        px[o4] = Math.min(255, Math.round(px[o4] + glowR[i]));
        px[o4 + 1] = Math.min(255, Math.round(px[o4 + 1] + glowG[i]));
        px[o4 + 2] = Math.min(255, Math.round(px[o4 + 2] + glowB[i]));
      }
    }
  }

  ctx.putImageData(img, 0, 0);
}

function loadTexture(dataUrl) {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => {
      const c = document.createElement("canvas");
      c.width = img.width;
      c.height = img.height;
      const ctx = c.getContext("2d");
      ctx.drawImage(img, 0, 0);
      resolve({ w: img.width, h: img.height, data: ctx.getImageData(0, 0, img.width, img.height).data });
    };
    img.src = dataUrl;
  });
}

async function init() {
  const loaded = await Promise.all(
    ITEMS.map(async (item) => {
      const tex = await loadTexture(item.texDataUrl);
      const built = buildTriangles(item.model, tex);
      const b = built.bounds;
      const cx = (b.minX + b.maxX) * 0.5;
      const cy = (b.minY + b.maxY) * 0.5;
      const cz = (b.minZ + b.maxZ) * 0.5;
      const radius = Math.max(7.2, Math.hypot(b.maxX - b.minX, b.maxY - b.minY, b.maxZ - b.minZ) * 0.52);

      const stageTris = [...built.tris];
      if (item.placement === "floor") {
        stageTris.push(...makeSolidBoxTris([-2, -2.2, -2], [18, -0.6, 18], [92, 62, 38]));
        stageTris.push(...makeSolidBoxTris([-2.2, -0.6, -2.2], [18.2, 0.0, 18.2], [225, 238, 248]));
      } else if (item.placement === "door") {
        stageTris.push(...makeSolidBoxTris([-3.2, -2.0, 7.5], [19.2, -0.5, 18.5], [86, 58, 36]));
        stageTris.push(...makeSolidBoxTris([-3.4, -0.5, 7.3], [19.4, 0.0, 18.7], [226, 239, 249]));
        stageTris.push(...makeSolidBoxTris([-2.6, 0.0, 12.6], [0.0, 32.0, 16.6], [76, 50, 30]));
        stageTris.push(...makeSolidBoxTris([16.0, 0.0, 12.6], [18.6, 32.0, 16.6], [76, 50, 30]));
        stageTris.push(...makeSolidBoxTris([-3.0, 32.0, 12.3], [19.0, 34.4, 16.9], [66, 43, 25]));
      } else {
        stageTris.push(...makeSolidBoxTris([-1, -1, 15.9], [17, 17, 17.5], [108, 74, 46]));
        stageTris.push(...makeSolidBoxTris([-1, 16.2, 15.5], [17, 17.4, 17.6], [76, 50, 30]));
      }

      return { ...item, tex, stageTris, center: [cx, cy, cz], radius, yaw: item.camYaw, pitch: item.camPitch, baseYaw: item.camYaw, basePitch: item.camPitch };
    })
  );

  const byId = Object.fromEntries(loaded.map((x) => [x.id, x]));
  const gifts = loaded.filter((x) => x.section === "gift");
  const core = loaded.filter((x) => x.section === "core");

  // Combined Festive Cabin Diorama featuring door, tree, wreath, lights, snowman + rich scatter of gift variants
  const dioramaTris = [
    ...makeSolidBoxTris([-43, -3.2, -21], [43, -1.2, 22], [86, 58, 36]),
    ...makeSolidBoxTris([-43.5, -1.2, -21.5], [43.5, 0, 22.5], [228, 240, 250]),
    ...makeSolidBoxTris([-43, 0, 17], [43, 36, 20.5], [104, 70, 44]),
    ...makeSolidBoxTris([-43.5, 34, 15.6], [43.5, 36.5, 21], [72, 47, 29]),
    ...makeSolidBoxTris([-43, 0, 16.3], [-40.2, 34, 17.5], [74, 49, 30]),
    ...makeSolidBoxTris([40.2, 0, 16.3], [43, 34, 17.5], [74, 49, 30]),
    // Timber doorframe & Festive Wreath Door on the left wall
    ...makeSolidBoxTris([-35.0, 0, 14.3], [-33.2, 29.8, 17.2], [68, 44, 26]),
    ...makeSolidBoxTris([-18.8, 0, 14.3], [-17.0, 29.8, 17.2], [68, 44, 26]),
    ...makeSolidBoxTris([-35.4, 29.5, 14.0], [-16.6, 31.4, 17.4], [62, 40, 23]),
    ...buildTriangles(byId.wreath_door.model, byId.wreath_door.tex, { offset: [-26.0, 0, 9.8], scale: 0.9 }).tris,
    // Centerpiece Christmas Tree
    ...buildTriangles(byId.christmas_tree.model, byId.christmas_tree.tex, { offset: [0, 0, 2.5], scale: 1.04 }).tris,
    // Rich mix of random gifts clustered around the tree!
    ...buildTriangles(byId.gift_red.model, byId.gift_red.tex, { offset: [-14.2, 0, -7.2], scale: 0.72, rotY: 22 }).tris,
    ...buildTriangles(byId.gift_peppermint.model, byId.gift_peppermint.tex, { offset: [-23.8, 0, -8.5], scale: 0.68, rotY: 15 }).tris,
    ...buildTriangles(byId.gift_green.model, byId.gift_green.tex, { offset: [11.8, 0, -6.8], scale: 0.72, rotY: -18 }).tris,
    ...buildTriangles(byId.gift_stack.model, byId.gift_stack.tex, { offset: [19.8, 0, -9.2], scale: 0.68, rotY: -12 }).tris,
    ...buildTriangles(byId.gift_trio.model, byId.gift_trio.tex, { offset: [-2.2, 0, -12.5], scale: 0.72, rotY: 8 }).tris,
    // Holiday wreath hung on the right cabin wall
    ...buildTriangles(byId.holiday_wreath.model, byId.holiday_wreath.tex, { offset: [16.5, 13.5, 9.95], scale: 0.88 }).tris,
    // Snowman on the far right porch
    ...buildTriangles(byId.festive_snowman.model, byId.festive_snowman.tex, { offset: [30.0, 0, 2.0], scale: 0.88, rotY: -22 }).tris,
    // Five tiled string-light spans along the top eave
    ...buildTriangles(byId.string_lights.model, byId.string_lights.tex, { offset: [-32, 20.5, 9.0], scale: 1.0 }).tris,
    ...buildTriangles(byId.string_lights.model, byId.string_lights.tex, { offset: [-16, 20.5, 9.0], scale: 1.0 }).tris,
    ...buildTriangles(byId.string_lights.model, byId.string_lights.tex, { offset: [0, 20.5, 9.0], scale: 1.0 }).tris,
    ...buildTriangles(byId.string_lights.model, byId.string_lights.tex, { offset: [16, 20.5, 9.0], scale: 1.0 }).tris,
    ...buildTriangles(byId.string_lights.model, byId.string_lights.tex, { offset: [32, 20.5, 9.0], scale: 1.0 }).tris,
  ];

  const heroCanvas = document.getElementById("hero-canvas");
  const heroStage = document.getElementById("hero-stage");
  const heroView = {
    stage: heroStage, canvas: heroCanvas, tris: dioramaTris,
    center: [0, 14.8, 1.5], radius: 34,
    yaw: 8, pitch: 12, baseYaw: 8, basePitch: 12,
    zoom: 1.24, maxW: 720, bgStyle: "hero",
  };

  const views = [heroView];

  function addCard(parent, item, extra = null) {
    const card = document.createElement("div");
    card.className = item.wide ? "card wide" : "card";
    card.innerHTML = \`
      <div class="stage">
        <canvas></canvas>
        <span class="badge">\${extra ? extra.badge : item.author}</span>
        <img class="tex-thumb" src="\${item.texDataUrl}" alt="\${item.id}" />
        \${extra && extra.roll ? '<button class="roll-btn" type="button">Roll Gift</button>' : ""}
      </div>
      <div class="meta">
        <div class="meta-left">
          <div class="name">\${extra ? extra.title : item.title}</div>
          <div class="sub">\${extra ? extra.subtitle : item.subtitle}</div>
        </div>
        <span class="pill">\${item.cubeCount}c</span>
      </div>
    \`;
    parent.appendChild(card);

    const stage = card.querySelector(".stage");
    const canvas = card.querySelector("canvas");
    const view = {
      stage, canvas,
      tris: item.stageTris,
      center: item.center,
      radius: item.radius,
      yaw: item.yaw,
      pitch: item.pitch,
      baseYaw: item.baseYaw,
      basePitch: item.basePitch,
      zoom: item.camZoom,
      maxW: item.wide ? 540 : 250,
      bgStyle: "card",
    };
    views.push(view);
    bindDrag(stage, view);
    return { card, view };
  }

  // Mount 6 cards in Core Grid: 5 Signature Decorations + 1 live Random Gift Roller card
  const coreGrid = document.getElementById("core-grid");
  addCard(coreGrid, byId.christmas_tree);
  addCard(coreGrid, byId.wreath_door);

  // Interactive Painting-Style Random Gift Roller card!
  let rollIdx = 5; // start on peppermint hatbox so it pops!
  const roller = addCard(coreGrid, gifts[rollIdx], {
    badge: "Random 1/10",
    title: "Christmas Gift (Random)",
    subtitle: "Now showing: " + gifts[rollIdx].title,
    roll: true,
  });
  const rollBtn = roller.card.querySelector(".roll-btn");
  const rollThumb = roller.card.querySelector(".tex-thumb");
  const rollSub = roller.card.querySelector(".sub");
  const rollPill = roller.card.querySelector(".pill");
  rollBtn.addEventListener("pointerdown", (e) => e.stopPropagation());
  rollBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    let next = rollIdx;
    while (next === rollIdx) next = Math.floor(Math.random() * gifts.length);
    rollIdx = next;
    const g = gifts[rollIdx];
    roller.view.tris = g.stageTris;
    roller.view.center = g.center;
    roller.view.radius = g.radius;
    roller.view.zoom = g.camZoom;
    rollThumb.src = g.texDataUrl;
    rollSub.textContent = "Now showing: " + g.title;
    rollPill.textContent = g.cubeCount + "c";
    drawOne(roller.view);
  });

  addCard(coreGrid, byId.holiday_wreath);
  addCard(coreGrid, byId.string_lights);
  addCard(coreGrid, byId.festive_snowman);

  // Mount all 10 Gift Variants in the Gift Grid
  const giftGrid = document.getElementById("gift-grid");
  for (const g of gifts) {
    addCard(giftGrid, g);
  }

  bindDrag(heroStage, heroView);

  function bindDrag(el, view) {
    let dragging = false, lx = 0, ly = 0;
    el.addEventListener("pointerdown", (e) => {
      dragging = true; lx = e.clientX; ly = e.clientY;
      el.setPointerCapture(e.pointerId);
    });
    el.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      const dx = e.clientX - lx, dy = e.clientY - ly;
      lx = e.clientX; ly = e.clientY;
      view.yaw = (view.yaw - dx * 0.85) % 360;
      view.pitch = Math.max(-20, Math.min(60, view.pitch + dy * 0.55));
      drawOne(view);
    });
    el.addEventListener("pointerup", () => { dragging = false; });
    el.addEventListener("pointercancel", () => { dragging = false; });
  }

  function syncSize(v) {
    const rect = v.stage.getBoundingClientRect();
    const cw = Math.max(100, Math.round(rect.width));
    const ch = Math.max(100, Math.round(rect.height));
    const scale = cw > v.maxW ? v.maxW / cw : 1;
    const tw = Math.max(100, Math.round(cw * scale));
    const th = Math.max(100, Math.round(ch * scale));
    if (v.canvas.width !== tw || v.canvas.height !== th) {
      v.canvas.width = tw;
      v.canvas.height = th;
      return true;
    }
    return false;
  }

  function drawOne(v) {
    syncSize(v);
    renderScene(v.canvas, v.tris, v.center, v.radius, v.yaw, v.pitch, v.zoom, state.night, v.bgStyle);
  }

  function drawAll() {
    for (const v of views) drawOne(v);
  }

  if (typeof ResizeObserver !== "undefined") {
    const ro = new ResizeObserver(() => {
      for (const v of views) {
        if (syncSize(v)) drawOne(v);
      }
    });
    for (const v of views) ro.observe(v.stage);
  }

  const btnNight = document.getElementById("mode-night");
  const btnDay = document.getElementById("mode-day");
  const btnFront = document.getElementById("angle-front");
  const btnHero = document.getElementById("angle-hero");
  const btnBack = document.getElementById("angle-back");
  const btnSpin = document.getElementById("toggle-spin");

  btnNight.onclick = () => { state.night = true; btnNight.classList.add("active"); btnDay.classList.remove("active"); drawAll(); };
  btnDay.onclick = () => { state.night = false; btnDay.classList.add("active"); btnNight.classList.remove("active"); drawAll(); };

  function setAnglePreset(mode) {
    state.preset = mode;
    [btnFront, btnHero, btnBack].forEach((b) => b.classList.remove("active"));
    if (mode === "front") {
      btnFront.classList.add("active");
      views.forEach((v) => { v.yaw = 0; v.pitch = 8; });
    } else if (mode === "back") {
      btnBack.classList.add("active");
      views.forEach((v) => { v.yaw = 162; v.pitch = 16; });
    } else {
      btnHero.classList.add("active");
      views.forEach((v) => { v.yaw = v.baseYaw; v.pitch = v.basePitch; });
    }
    drawAll();
  }
  btnFront.onclick = () => setAnglePreset("front");
  btnHero.onclick = () => setAnglePreset("hero");
  btnBack.onclick = () => setAnglePreset("back");

  let raf = 0;
  function tick() {
    if (!state.spin) return;
    for (let i = 1; i < views.length; i++) {
      views[i].yaw = (views[i].yaw + 1.4) % 360;
      drawOne(views[i]);
    }
    raf = requestAnimationFrame(tick);
  }
  btnSpin.onclick = () => {
    state.spin = !state.spin;
    btnSpin.classList.toggle("active", state.spin);
    if (state.spin) tick();
    else cancelAnimationFrame(raf);
  };

  drawAll();
  window.__RENDER_READY = true;
}

init();
</script>
</body>
</html>`;
}

fs.mkdirSync(OUT_DIR, { recursive: true });
const items = loadModels();
const outPath = path.join(OUT_DIR, "showcase.html");
fs.writeFileSync(outPath, buildHtml(items), "utf8");
console.log(`Generated ${outPath} (${items.length} models embedded).`);
