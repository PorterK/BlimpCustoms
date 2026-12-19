#!/usr/bin/env node
/**
 * Renders an authentic Minecraft Inventory & Survival Crafting Recipe preview showing
 * all 15 BlimpCustoms items using their EXACT `display.gui` orthographic transforms
 * directly from resourcepack/assets/blimpcustoms/models/item/*.json + textures.
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const NS_DIR = path.join(ROOT, "resourcepack", "assets", "blimpcustoms");
const OUT_PATH = path.join(ROOT, "renders", "inventory_icons.html");

const ITEMS = [
  { id: "christmas_tree", name: "Christmas Tree", tag: "Floor · 10 Tunes", primary: true },
  { id: "gift_red", name: "Christmas Gift (Random)", tag: "1-of-10 Styles", primary: true, alias: "christmas_gift" },
  { id: "holiday_wreath", name: "Holiday Wreath", tag: "Wall · Light 5", primary: true },
  { id: "string_lights", name: "Festive String Lights", tag: "Wall · Tileable", primary: true },
  { id: "festive_snowman", name: "Festive Snowman", tag: "Floor", primary: true },
  { id: "wreath_door", name: "Festive Wreath Door", tag: "Door 1×2 · Opens", primary: true },
  { id: "gift_red", name: "Crimson & Gold Gift", tag: "Gift #1" },
  { id: "gift_green", name: "Emerald Striped Gift", tag: "Gift #2" },
  { id: "gift_blue", name: "Frosty Snowflake Gift", tag: "Gift #3" },
  { id: "gift_gold", name: "Gilded Velvet Gift", tag: "Gift #4" },
  { id: "gift_plaid", name: "Cabin Tartan Gift", tag: "Gift #5" },
  { id: "gift_peppermint", name: "Peppermint Hatbox", tag: "Gift #6" },
  { id: "gift_purple", name: "Sugarplum Star Gift", tag: "Gift #7" },
  { id: "gift_kraft", name: "Nordic Kraft Parcel", tag: "Gift #8" },
  { id: "gift_stack", name: "Double-Stacked Gifts", tag: "Gift #9" },
  { id: "gift_trio", name: "Mini Gift Trio", tag: "Gift #10" },
];

const RECIPES = [
  {
    resultId: "christmas_tree",
    title: "Christmas Tree",
    count: 1,
    grid: ["", "G", "", "S", "T", "S", "S", "P", "S"],
    legend: "G Gold Ingot · S Spruce Leaves · T Torch · P Flower Pot",
  },
  {
    resultId: "gift_red",
    title: "Christmas Gift (Random)",
    count: 2,
    grid: ["", "St", "", "Pa", "W", "Pa", "Pa", "Pa", "Pa"],
    legend: "St String · Pa Paper · W Any Wool (places 1 of 10 styles!)",
  },
  {
    resultId: "holiday_wreath",
    title: "Holiday Wreath",
    count: 1,
    grid: ["S", "B", "S", "S", "", "S", "S", "R", "S"],
    legend: "S Spruce Leaves · B Sweet Berries · R Red Wool",
  },
  {
    resultId: "string_lights",
    title: "Festive String Lights",
    count: 4,
    grid: ["St", "St", "St", "Gl", "Rd", "Gl", "", "", ""],
    legend: "St String · Gl Glowstone Dust · Rd Redstone",
  },
  {
    resultId: "festive_snowman",
    title: "Festive Snowman",
    count: 1,
    grid: ["", "Bk", "", "Ca", "Sn", "R", "", "Sn", ""],
    legend: "Bk Black Wool · Ca Carrot · Sn Snow Block · R Red Wool",
  },
  {
    resultId: "wreath_door",
    title: "Festive Wreath Door",
    count: 1,
    grid: ["", "B", "", "S", "Dr", "S", "", "R", ""],
    legend: "B Sweet Berries · S Spruce Leaves · Dr Spruce Door · R Red Wool",
  },
];

const uniqueIds = [...new Set(ITEMS.map((i) => i.id))];
const modelMap = {};
for (const id of uniqueIds) {
  const model = JSON.parse(fs.readFileSync(path.join(NS_DIR, "models", "item", `${id}.json`), "utf8"));
  const texB64 = fs.readFileSync(path.join(NS_DIR, "textures", "item", `${id}.png`)).toString("base64");
  modelMap[id] = { model, texDataUrl: `data:image/png;base64,${texB64}` };
}

const html = `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>BlimpCustoms — Inventory Icons &amp; Survival Recipes</title>
<style>
  * { box-sizing: border-box; }
  html, body {
    margin: 0;
    padding: 0;
    font-family: var(--font-sans, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif);
    color: var(--foreground, #e5e7eb);
  }
  .wrap { display: flex; flex-direction: column; gap: 12px; }
  .panel {
    background: var(--card, rgba(255,255,255,0.04));
    border: 1px solid var(--border, rgba(255,255,255,0.1));
    border-radius: var(--radius, 10px);
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .head {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 8px;
  }
  .title { font-size: 13px; font-weight: 600; }
  .sub { font-size: 11px; color: var(--muted-foreground, #9ca3af); }

  /* Authentic Minecraft Inventory Chest Look */
  .mc-chest {
    background: #c6c6c6;
    border: 3px solid #555555;
    box-shadow: inset 3px 3px 0 #ffffff, inset -3px -3px 0 #555555;
    border-radius: 4px;
    padding: 10px;
    color: #3f3f3f;
  }
  .mc-label {
    font-family: var(--font-mono, ui-monospace, monospace);
    font-size: 11px;
    font-weight: 700;
    color: #404040;
    margin-bottom: 6px;
    display: flex;
    justify-content: space-between;
  }
  .mc-grid {
    display: grid;
    grid-template-columns: repeat(8, minmax(0, 1fr));
    gap: 4px;
  }
  @media (max-width: 520px) {
    .mc-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  }
  .slot-wrap {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
  }
  .mc-slot {
    position: relative;
    width: 100%;
    aspect-ratio: 1 / 1;
    background: #8b8b8b;
    border-top: 2px solid #373737;
    border-left: 2px solid #373737;
    border-right: 2px solid #ffffff;
    border-bottom: 2px solid #ffffff;
    display: flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
  }
  .mc-slot:hover { background: #a8a8a8; }
  .mc-slot.primary {
    box-shadow: inset 0 0 0 2px #f59e0b;
  }
  .mc-slot canvas {
    width: 92%;
    height: 92%;
    image-rendering: pixelated;
    display: block;
  }
  .slot-cap {
    font-size: 9.5px;
    line-height: 1.15;
    text-align: center;
    color: #2c2c2c;
    font-weight: 600;
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .mc-tooltip {
    margin-top: 8px;
    background: #14081e;
    border: 2px solid #3b1768;
    border-radius: 4px;
    padding: 6px 10px;
    font-family: var(--font-mono, ui-monospace, monospace);
    font-size: 11px;
    color: #f8fafc;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .mc-tooltip .tt-id { color: #94a3b8; font-size: 10px; }

  /* Survival Crafting Recipe Cards */
  .recipes-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }
  @media (max-width: 560px) {
    .recipes-grid { grid-template-columns: 1fr; }
  }
  .recipe-card {
    background: var(--secondary, rgba(255,255,255,0.04));
    border: 1px solid var(--border, rgba(255,255,255,0.1));
    border-radius: 8px;
    padding: 9px 10px;
    display: flex;
    flex-direction: column;
    gap: 7px;
  }
  .recipe-head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 6px;
  }
  .recipe-name { font-size: 12px; font-weight: 600; }
  .recipe-out { font-size: 10.5px; color: var(--muted-foreground, #9ca3af); font-family: var(--font-mono, monospace); }
  .recipe-row {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .craft-3x3 {
    display: grid;
    grid-template-columns: repeat(3, 34px);
    grid-template-rows: repeat(3, 34px);
    gap: 2px;
    background: #c6c6c6;
    padding: 4px;
    border: 2px solid #555;
    border-radius: 3px;
  }
  .ing-cell {
    background: #8b8b8b;
    border-top: 2px solid #373737;
    border-left: 2px solid #373737;
    border-right: 1px solid #fff;
    border-bottom: 1px solid #fff;
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: var(--font-mono, monospace);
    font-size: 10px;
    font-weight: 700;
    color: #fff;
    text-shadow: 1px 1px 0 rgba(0,0,0,0.65);
  }
  .ing-badge {
    width: 24px;
    height: 24px;
    border-radius: 3px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 9.5px;
    box-shadow: inset 1px 1px 0 rgba(255,255,255,0.3), inset -1px -1px 0 rgba(0,0,0,0.35);
  }
  .arrow {
    font-size: 18px;
    font-weight: 700;
    color: var(--muted-foreground, #9ca3af);
  }
  .result-slot {
    position: relative;
    width: 56px;
    height: 56px;
    background: #8b8b8b;
    border-top: 2px solid #373737;
    border-left: 2px solid #373737;
    border-right: 2px solid #ffffff;
    border-bottom: 2px solid #ffffff;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .result-slot canvas {
    width: 50px;
    height: 50px;
    image-rendering: pixelated;
  }
  .stack-num {
    position: absolute;
    right: 3px;
    bottom: 1px;
    font-family: var(--font-mono, monospace);
    font-size: 12px;
    font-weight: 800;
    color: #ffffff;
    text-shadow: 1.5px 1.5px 0 #1f1f1f;
  }
  .legend {
    font-size: 10px;
    color: var(--muted-foreground, #9ca3af);
    line-height: 1.3;
  }
</style>
</head>
<body>
<div class="wrap">
  <div class="panel">
    <div class="head">
      <div class="title">In-Game Inventory Icons (Live 3D Models via Minecraft 26.4.1 item_model)</div>
      <div class="sub">Rendered with each model's exact display.gui transform · gold border = primary /blimp items</div>
    </div>
    <div class="mc-chest">
      <div class="mc-label">
        <span>BlimpCustoms Catalog (Hover any slot to inspect)</span>
        <span>3D Orthographic GUI Preview</span>
      </div>
      <div class="mc-grid" id="inv-grid"></div>
      <div class="mc-tooltip" id="tooltip">
        <span id="tt-name">Christmas Tree</span>
        <span class="tt-id" id="tt-id">blimpcustoms:christmas_tree · Floor · 10 Tunes</span>
      </div>
    </div>
  </div>

  <div class="panel">
    <div class="head">
      <div class="title">Survival Crafting Recipes (Auto-unlocked in Recipe Book)</div>
      <div class="sub">6 shaped recipes · Christmas Gift crafts ×2 stackable random-style boxes</div>
    </div>
    <div class="recipes-grid" id="recipes-grid"></div>
  </div>
</div>

<script>
const ITEMS = ${JSON.stringify(ITEMS)};
const RECIPES = ${JSON.stringify(RECIPES)};
const MODELS = ${JSON.stringify(modelMap)};

const ING_STYLE = {
  G:  ["#f5c542", "#5a3d00", "G"],
  S:  ["#2d6a3e", "#e8f5e9", "S"],
  T:  ["#f59e0b", "#451a03", "T"],
  P:  ["#9c523b", "#fff3e0", "P"],
  St: ["#e2e8f0", "#334155", "St"],
  Pa: ["#f8fafc", "#334155", "Pa"],
  W:  ["#d946ef", "#ffffff", "W"],
  B:  ["#dc2626", "#ffffff", "B"],
  R:  ["#b91c1c", "#ffffff", "R"],
  Gl: ["#fde047", "#713f12", "Gl"],
  Rd: ["#ef4444", "#ffffff", "Rd"],
  Bk: ["#1e293b", "#f8fafc", "Bk"],
  Ca: ["#f97316", "#ffffff", "Ca"],
  Sn: ["#e0f2fe", "#0c4a6e", "Sn"],
  Dr: ["#78492a", "#fef3c7", "Dr"],
};

function rotPt(p, o, axis, deg) {
  if (!deg) return p;
  const r = (deg * Math.PI) / 180, c = Math.cos(r), s = Math.sin(r);
  const x = p[0] - o[0], y = p[1] - o[1], z = p[2] - o[2];
  if (axis === "x") return [x + o[0], y * c - z * s + o[1], y * s + z * c + o[2]];
  if (axis === "y") return [x * c + z * s + o[0], y + o[1], -x * s + z * c + o[2]];
  return [x * c - y * s + o[0], x * s + y * c + o[1], z + o[2]];
}

function faceQuad(f, t, dir, uv, faceRot) {
  const [x1, y1, z1] = f, [x2, y2, z2] = t;
  let verts, normal;
  if (dir === "north") { verts = [[x2,y2,z1],[x1,y2,z1],[x1,y1,z1],[x2,y1,z1]]; normal = [0,0,-1]; }
  else if (dir === "south") { verts = [[x1,y2,z2],[x2,y2,z2],[x2,y1,z2],[x1,y1,z2]]; normal = [0,0,1]; }
  else if (dir === "east") { verts = [[x2,y2,z2],[x2,y2,z1],[x2,y1,z1],[x2,y1,z2]]; normal = [1,0,0]; }
  else if (dir === "west") { verts = [[x1,y2,z1],[x1,y2,z2],[x1,y1,z2],[x1,y1,z1]]; normal = [-1,0,0]; }
  else if (dir === "up") { verts = [[x1,y2,z1],[x2,y2,z1],[x2,y2,z2],[x1,y2,z2]]; normal = [0,1,0]; }
  else if (dir === "down") { verts = [[x1,y1,z2],[x2,y1,z2],[x2,y1,z1],[x1,y1,z1]]; normal = [0,-1,0]; }
  else return null;
  const [u1, v1, u2, v2] = uv || [0, 0, 16, 16];
  let uvs = [[u1,v1],[u2,v1],[u2,v2],[u1,v2]];
  const st = (((faceRot || 0) / 90) % 4 + 4) % 4;
  for (let i = 0; i < st; i++) uvs = [uvs[3], uvs[0], uvs[1], uvs[2]];
  return { verts, uvs, normal };
}

function loadTex(url) {
  return new Promise((res) => {
    const img = new Image();
    img.onload = () => {
      const c = document.createElement("canvas");
      c.width = img.width; c.height = img.height;
      const ctx = c.getContext("2d");
      ctx.drawImage(img, 0, 0);
      res({ w: img.width, h: img.height, data: ctx.getImageData(0, 0, img.width, img.height).data });
    };
    img.src = url;
  });
}

// Minecraft's exact orthographic GUI item renderer using display.gui transform
function renderGuiIcon(canvas, model, tex) {
  const W = canvas.width, H = canvas.height;
  const ctx = canvas.getContext("2d");
  const img = ctx.createImageData(W, H);
  const px = img.data;
  const zbuf = new Float32Array(W * H);
  zbuf.fill(-Infinity); // looking from +Z toward -Z in Minecraft GUI space

  const gui = (model.display && model.display.gui) || { rotation: [30, 225, 0], translation: [0, 0, 0], scale: [0.625, 0.625, 0.625] };
  const rot = gui.rotation || [0, 0, 0];
  const tr = gui.translation || [0, 0, 0];
  const sc = gui.scale || [1, 1, 1];

  // Apply Minecraft GUI transform: center at (8,8,8) -> scale -> rotate Y then X then Z -> translate
  function guiXform(v) {
    let p = [(v[0] - 8) * sc[0], (v[1] - 8) * sc[1], (v[2] - 8) * sc[2]];
    p = rotPt(p, [0, 0, 0], "y", rot[1] || 0);
    p = rotPt(p, [0, 0, 0], "x", rot[0] || 0);
    p = rotPt(p, [0, 0, 0], "z", rot[2] || 0);
    return [p[0] + tr[0], p[1] + tr[1], p[2] + tr[2]];
  }
  function guiNormal(n) {
    let p = rotPt(n, [0, 0, 0], "y", rot[1] || 0);
    p = rotPt(p, [0, 0, 0], "x", rot[0] || 0);
    p = rotPt(p, [0, 0, 0], "z", rot[2] || 0);
    return p;
  }

  const tris = [];
  for (const el of model.elements || []) {
    const emissive = el.shade === false || (el.light_emission || 0) > 0;
    const er = el.rotation;
    for (const [dir, face] of Object.entries(el.faces || {})) {
      const q = faceQuad(el.from, el.to, dir, face.uv, face.rotation);
      if (!q) continue;
      let verts = q.verts, normal = q.normal;
      if (er && er.angle) {
        verts = verts.map((v) => rotPt(v, er.origin, er.axis, er.angle));
        normal = rotPt(normal, [0, 0, 0], er.axis, er.angle);
      }
      const tv = verts.map(guiXform);
      const tn = guiNormal(normal);
      const u = q.uvs;
      tris.push({ v0: tv[0], v1: tv[1], v2: tv[2], uv0: u[0], uv1: u[1], uv2: u[2], n: tn, emissive });
      tris.push({ v0: tv[0], v1: tv[2], v2: tv[3], uv0: u[0], uv1: u[2], uv2: u[3], n: tn, emissive });
    }
  }

  // Orthographic viewport: [-8..+8] maps to [0..W]
  const ppu = W / 16.0;
  const cx = W * 0.5, cy = H * 0.5;
  const ldx = -0.35, ldy = 0.78, ldz = 0.52;

  for (const tri of tris) {
    if (tri.n[2] <= -0.001) continue; // back-facing in +Z orthographic view
    const p0 = [cx + tri.v0[0] * ppu, cy - tri.v0[1] * ppu, tri.v0[2]];
    const p1 = [cx + tri.v1[0] * ppu, cy - tri.v1[1] * ppu, tri.v1[2]];
    const p2 = [cx + tri.v2[0] * ppu, cy - tri.v2[1] * ppu, tri.v2[2]];

    const minX = Math.max(0, Math.floor(Math.min(p0[0], p1[0], p2[0])));
    const maxX = Math.min(W - 1, Math.ceil(Math.max(p0[0], p1[0], p2[0])));
    const minY = Math.max(0, Math.floor(Math.min(p0[1], p1[1], p2[1])));
    const maxY = Math.min(H - 1, Math.ceil(Math.max(p0[1], p1[1], p2[1])));
    if (minX > maxX || minY > maxY) continue;

    const area = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p2[0] - p0[0]) * (p1[1] - p0[1]);
    if (Math.abs(area) < 0.001) continue;
    const invA = 1 / area;

    const shade = tri.emissive ? 1.12 : (0.64 + 0.36 * Math.max(0, tri.n[0] * ldx + tri.n[1] * ldy + tri.n[2] * ldz));
    const tw = tex.w, th = tex.h, tdata = tex.data;

    for (let y = minY; y <= maxY; y++) {
      const py = y + 0.5;
      for (let x = minX; x <= maxX; x++) {
        const pxC = x + 0.5;
        const w0 = ((p1[0] - pxC) * (p2[1] - py) - (p2[0] - pxC) * (p1[1] - py)) * invA;
        const w1 = ((p2[0] - pxC) * (p0[1] - py) - (p0[0] - pxC) * (p2[1] - py)) * invA;
        const w2 = 1 - w0 - w1;
        if (w0 < -0.001 || w1 < -0.001 || w2 < -0.001) continue;

        const z = w0 * p0[2] + w1 * p1[2] + w2 * p2[2];
        const idx = y * W + x;
        if (z <= zbuf[idx]) continue;

        const u = w0 * tri.uv0[0] + w1 * tri.uv1[0] + w2 * tri.uv2[0];
        const v = w0 * tri.uv0[1] + w1 * tri.uv1[1] + w2 * tri.uv2[1];
        const tx = Math.max(0, Math.min(tw - 1, Math.floor((u / 16) * tw)));
        const ty = Math.max(0, Math.min(th - 1, Math.floor((v / 16) * th)));
        const ti4 = (ty * tw + tx) * 4;
        if (tdata[ti4 + 3] < 128) continue;

        zbuf[idx] = z;
        const o4 = idx * 4;
        px[o4] = Math.min(255, Math.round(tdata[ti4] * shade));
        px[o4 + 1] = Math.min(255, Math.round(tdata[ti4 + 1] * shade));
        px[o4 + 2] = Math.min(255, Math.round(tdata[ti4 + 2] * shade));
        px[o4 + 3] = 255;
      }
    }
  }
  ctx.putImageData(img, 0, 0);
}

async function init() {
  const loaded = {};
  for (const [id, entry] of Object.entries(MODELS)) {
    loaded[id] = { model: entry.model, tex: await loadTex(entry.texDataUrl) };
  }

  // Render Inventory Grid
  const invGrid = document.getElementById("inv-grid");
  const ttName = document.getElementById("tt-name");
  const ttId = document.getElementById("tt-id");

  for (const item of ITEMS) {
    const wrap = document.createElement("div");
    wrap.className = "slot-wrap";
    const slot = document.createElement("div");
    slot.className = item.primary ? "mc-slot primary" : "mc-slot";
    const canvas = document.createElement("canvas");
    canvas.width = 96;
    canvas.height = 96;
    slot.appendChild(canvas);
    renderGuiIcon(canvas, loaded[item.id].model, loaded[item.id].tex);

    const cap = document.createElement("div");
    cap.className = "slot-cap";
    cap.textContent = item.name.replace(" Gifts", "").replace(" Gift", "").replace("Festive ", "");

    slot.addEventListener("mouseenter", () => {
      ttName.textContent = item.name;
      ttId.textContent = "blimpcustoms:" + (item.alias || item.id) + " · " + item.tag;
    });

    wrap.appendChild(slot);
    wrap.appendChild(cap);
    invGrid.appendChild(wrap);
  }

  // Render Survival Crafting Recipes
  const recGrid = document.getElementById("recipes-grid");
  for (const r of RECIPES) {
    const card = document.createElement("div");
    card.className = "recipe-card";
    const cellsHtml = r.grid
      .map((code) => {
        if (!code) return '<div class="ing-cell"></div>';
        const [bg, fg, txt] = ING_STYLE[code];
        return '<div class="ing-cell"><span class="ing-badge" style="background:' + bg + ';color:' + fg + '">' + txt + "</span></div>";
      })
      .join("");
    card.innerHTML = \`
      <div class="recipe-head">
        <div class="recipe-name">\${r.title}</div>
        <div class="recipe-out">×\${r.count}</div>
      </div>
      <div class="recipe-row">
        <div class="craft-3x3">\${cellsHtml}</div>
        <div class="arrow">→</div>
        <div class="result-slot">
          <canvas width="96" height="96"></canvas>
          \${r.count > 1 ? '<span class="stack-num">' + r.count + "</span>" : ""}
        </div>
      </div>
      <div class="legend">\${r.legend}</div>
    \`;
    recGrid.appendChild(card);
    const resCanvas = card.querySelector(".result-slot canvas");
    renderGuiIcon(resCanvas, loaded[r.resultId].model, loaded[r.resultId].tex);
  }
}

init();
</script>
</body>
</html>`;

fs.mkdirSync(path.dirname(OUT_PATH), { recursive: true });
fs.writeFileSync(OUT_PATH, html, "utf8");
console.log(`Generated ${OUT_PATH}`);
