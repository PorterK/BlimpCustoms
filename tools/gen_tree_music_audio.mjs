#!/usr/bin/env node
/**
 * Synthesizes an authentic Minecraft note-block stereo WAV preview (44.1 kHz, 16-bit PCM)
 * directly from renders/tunes.json exported from compiled net.kalob.BlimpCustoms.TreeMusic.
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const TUNES_PATH = path.join(ROOT, "renders", "tunes.json");
const WAV_PATH = path.join(ROOT, "renders", "tree_music_preview.wav");
const TIMELINE_PATH = path.join(ROOT, "renders", "medley_timeline.json");

const SAMPLE_RATE = 44100;
const TICK_SEC = 1 / 20; // 20 Minecraft ticks per second

// Clean resolved musical phrases from each of the 4 TreeMusic tunes
const SEGMENTS = [
  { id: "JINGLE_BELLS", startTick: 192, endTick: 396 },
  { id: "WE_WISH_YOU", startTick: 0, endTick: 176 },
  { id: "SILENT_NIGHT", startTick: 0, endTick: 256 },
  { id: "DECK_THE_HALLS", startTick: 0, endTick: 108 },
];

const tunesById = Object.fromEntries(
  JSON.parse(fs.readFileSync(TUNES_PATH, "utf8")).map((t) => [t.id, t])
);

const timelineSegments = [];
const allNotes = [];
let cursorSec = 0.45; // brief cozy intro breath

for (const seg of SEGMENTS) {
  const tune = tunesById[seg.id];
  if (!tune) throw new Error(`Missing tune ${seg.id}`);
  const durSec = (seg.endTick - seg.startTick) * TICK_SEC;
  timelineSegments.push({
    id: tune.id,
    title: tune.title,
    startSec: cursorSec,
    endSec: cursorSec + durSec,
  });

  for (const n of tune.notes) {
    if (n.tick >= seg.startTick && n.tick < seg.endTick) {
      allNotes.push({
        timeSec: cursorSec + (n.tick - seg.startTick) * TICK_SEC,
        inst: n.inst,
        semi: n.semi,
        pitch: n.pitch,
        vol: n.vol,
      });
    }
  }
  cursorSec += durSec + 0.65; // gentle breath between carols
}

const totalDurationSec = cursorSec + 1.1; // let final reverb ring out cleanly
const totalSamples = Math.ceil(totalDurationSec * SAMPLE_RATE);
const left = new Float32Array(totalSamples);
const right = new Float32Array(totalSamples);

function mixNote(ev) {
  const startSample = Math.floor(ev.timeSec * SAMPLE_RATE);
  const pitch = ev.pitch; // 2^((semi - 12)/12), matches Minecraft exactly
  // Stereo spread gently by pitch so bells dance left-to-right across the tree
  const pan = Math.max(-0.45, Math.min(0.45, ((ev.semi - 12) / 14) * 0.38));
  const gainL = Math.cos(((pan + 1) * Math.PI) / 4);
  const gainR = Math.sin(((pan + 1) * Math.PI) / 4);

  let baseHz, durSec, partials, amp;
  if (ev.inst === "BELL") {
    // Minecraft gold block glockenspiel: F#5 (739.99 Hz) at pitch=1.0
    baseHz = 739.9888 * pitch;
    durSec = 1.45;
    amp = 0.28 * ev.vol;
    partials = [
      [1.0, 1.0, 2.7],
      [2.0, 0.34, 5.2],
      [2.756, 0.22, 7.8],
      [4.07, 0.09, 12.0],
    ];
  } else if (ev.inst === "CHIME") {
    // Minecraft packed ice chime / celesta: F#5 (739.99 Hz) at pitch=1.0
    baseHz = 739.9888 * pitch;
    durSec = 1.55;
    amp = 0.26 * ev.vol;
    partials = [
      [1.0, 1.0, 2.4],
      [2.0, 0.42, 4.4],
      [3.0, 0.16, 6.8],
      [5.0, 0.06, 11.5],
    ];
  } else if (ev.inst === "HARP") {
    // Minecraft dirt/default harp: F#4 (369.99 Hz) at pitch=1.0
    baseHz = 369.9944 * pitch;
    durSec = 1.15;
    amp = 0.24 * ev.vol;
    partials = [
      [1.0, 1.0, 3.6],
      [2.0, 0.48, 5.6],
      [3.0, 0.18, 8.2],
      [4.0, 0.08, 11.5],
    ];
  } else {
    // Minecraft wood bass: warm blend of F#2 (92.5 Hz) + woody F#3 (185 Hz) for clarity on all speakers
    baseHz = 184.9972 * pitch;
    durSec = 0.72;
    amp = 0.22 * ev.vol;
    partials = [
      [0.5, 0.65, 5.0],
      [1.0, 0.85, 6.4],
      [2.0, 0.24, 10.5],
    ];
  }

  const len = Math.min(totalSamples - startSample, Math.floor(durSec * SAMPLE_RATE));
  const twoPi = 2 * Math.PI;
  const attackSamples = Math.floor(0.004 * SAMPLE_RATE);

  for (let i = 0; i < len; i++) {
    const t = i / SAMPLE_RATE;
    const attack = i < attackSamples ? i / attackSamples : 1.0;
    let s = 0;
    for (let p = 0; p < partials.length; p++) {
      const [mult, weight, decay] = partials[p];
      const f = baseHz * mult;
      if (f < SAMPLE_RATE * 0.44) {
        s += weight * Math.sin(twoPi * f * t) * Math.exp(-decay * t);
      }
    }
    // Subtle mallet tap transient on bell/chime
    if ((ev.inst === "BELL" || ev.inst === "CHIME") && t < 0.014) {
      s += 0.12 * Math.sin(twoPi * baseHz * 6.2 * t) * Math.exp(-260 * t);
    }
    const sample = s * attack * amp;
    const idx = startSample + i;
    left[idx] += sample * gainL;
    right[idx] += sample * gainR;
  }
}

for (const ev of allNotes) mixNote(ev);

// Cozy winter cabin stereo reverb (multi-tap prime delays)
const tapsL = [
  [Math.floor(0.043 * SAMPLE_RATE), 0.19],
  [Math.floor(0.089 * SAMPLE_RATE), 0.13],
  [Math.floor(0.149 * SAMPLE_RATE), 0.08],
  [Math.floor(0.223 * SAMPLE_RATE), 0.05],
];
const tapsR = [
  [Math.floor(0.051 * SAMPLE_RATE), 0.19],
  [Math.floor(0.097 * SAMPLE_RATE), 0.13],
  [Math.floor(0.163 * SAMPLE_RATE), 0.08],
  [Math.floor(0.239 * SAMPLE_RATE), 0.05],
];
const wetL = new Float32Array(totalSamples);
const wetR = new Float32Array(totalSamples);
for (let i = 0; i < totalSamples; i++) {
  let l = left[i], r = right[i];
  for (const [d, g] of tapsL) if (i >= d) l += right[i - d] * g;
  for (const [d, g] of tapsR) if (i >= d) r += left[i - d] * g;
  wetL[i] = l;
  wetR[i] = r;
}

// Normalize gently to -1.5 dBFS with soft limiter
let peak = 0.001;
for (let i = 0; i < totalSamples; i++) {
  const a = Math.max(Math.abs(wetL[i]), Math.abs(wetR[i]));
  if (a > peak) peak = a;
}
const norm = Math.min(1.8, 0.86 / peak);

// Write 16-bit Stereo WAV
const dataSize = totalSamples * 4;
const buf = Buffer.alloc(44 + dataSize);
buf.write("RIFF", 0);
buf.writeUInt32LE(36 + dataSize, 4);
buf.write("WAVE", 8);
buf.write("fmt ", 12);
buf.writeUInt32LE(16, 16);
buf.writeUInt16LE(1, 20); // PCM
buf.writeUInt16LE(2, 22); // Stereo
buf.writeUInt32LE(SAMPLE_RATE, 24);
buf.writeUInt32LE(SAMPLE_RATE * 4, 28);
buf.writeUInt16LE(4, 32);
buf.writeUInt16LE(16, 34);
buf.write("data", 36);
buf.writeUInt32LE(dataSize, 40);

let off = 44;
for (let i = 0; i < totalSamples; i++) {
  const sl = Math.tanh(wetL[i] * norm);
  const sr = Math.tanh(wetR[i] * norm);
  buf.writeInt16LE(Math.max(-32767, Math.min(32767, Math.round(sl * 32767))), off);
  buf.writeInt16LE(Math.max(-32767, Math.min(32767, Math.round(sr * 32767))), off + 2);
  off += 4;
}

fs.writeFileSync(WAV_PATH, buf);
fs.writeFileSync(
  TIMELINE_PATH,
  JSON.stringify({ totalDurationSec, segments: timelineSegments, notes: allNotes }, null, 2)
);

console.log(
  `Synthesized ${WAV_PATH} (${totalDurationSec.toFixed(2)}s, ${allNotes.length} note events, ${(buf.length / 1024).toFixed(0)} KB).`
);
