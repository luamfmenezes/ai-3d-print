#!/usr/bin/env node
// Measure on the board: the user (or Claude) draws lines/arrows on top of a phone photo and writes the
// known length next to one of them ("30cm", "300 mm"). Lines labelled with a number are references; the
// others (unlabelled, or labelled with a name such as "A" or "?") get measured. Lines are mapped to pixels
// of the full-resolution original and handed to measure.py (scale mode).
//
//   node tools/helpers/board_measure.mjs [--board main] [--image <elementId>] [--click-px 3] [--dry]
//   --dry: only print the lines in original-photo pixels (to reuse with measure.py --plane, mark_image.py)
//
// A label belongs to a line when it is bound to it (Excalidraw arrow label) or is the nearest text within
// 120 scene units of the line.
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { readScene, boardDir } from "../sketchboard/lib.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith("--")) opt[argv[i].slice(2)] = argv[i + 1] && !argv[i + 1].startsWith("--") ? argv[++i] : true;
const board = String(opt.board || "main").replace(/[^a-zA-Z0-9_-]/g, "");
const els = readScene(board).elements.filter((e) => !e.isDeleted);

const images = els.filter((e) => e.type === "image" && e.customData?.original && (!opt.image || e.id === opt.image));
if (!images.length) { console.error(`no phone photo on board "${board}"${opt.image ? ` with id ${opt.image}` : ""} (see: node tools/sketchboard/cli.mjs uploads)`); process.exit(1); }

const LEN = /(\d+(?:[.,]\d+)?)\s*(mm|cm|m)\b/i;
const segDist = (p, a, b) => {
  const dx = b[0] - a[0], dy = b[1] - a[1], L2 = dx * dx + dy * dy || 1;
  const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2));
  return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy);
};
const texts = els.filter((e) => e.type === "text");

for (const img of images) {
  const c = img.customData;
  const [ow, oh] = c.originalSize;
  if (img.angle) console.warn(`warning: image ${img.id} is rotated on the board; results will be wrong`);
  const inside = ([x, y]) => x >= img.x && x <= img.x + img.width && y >= img.y && y <= img.y + img.height;
  const toPx = ([x, y]) => [((x - img.x) / img.width) * ow, ((y - img.y) / img.height) * oh].map((v) => Math.round(v * 10) / 10);

  const lines = els.filter((e) => (e.type === "line" || e.type === "arrow") && e.points?.length >= 2)
    .map((e) => ({ e, a: [e.x + e.points[0][0], e.y + e.points[0][1]], b: [e.x + e.points.at(-1)[0], e.y + e.points.at(-1)[1]] }))
    .filter(({ a, b }) => inside(a) && inside(b));
  if (!lines.length) { console.log(`${img.id}: no lines drawn on this photo`); continue; }

  // labels: bound text first, then nearest free text
  const used = new Set();
  for (const l of lines) {
    const bound = texts.find((t) => t.containerId === l.e.id);
    if (bound) { l.label = bound.text; used.add(bound.id); }
  }
  for (const l of lines.filter((l) => !l.label)) {
    let best = null, bd = 120;
    for (const t of texts) {
      if (used.has(t.id)) continue;
      const center = [t.x + t.width / 2, t.y + t.height / 2];
      const d = Math.min(segDist(center, l.a, l.b), segDist([t.x, t.y], l.a, l.b), segDist([t.x + t.width, t.y + t.height], l.a, l.b));
      if (d < bd) { bd = d; best = t; }
    }
    if (best) { l.label = best.text; used.add(best.id); }
  }

  const refs = [], segs = [];
  let n = 0;
  for (const l of lines) {
    const [p, q] = [toPx(l.a), toPx(l.b)];
    const m = l.label && l.label.match(LEN);
    const pts = `${p.join(",")} ${q.join(",")}`;
    if (m) refs.push(`${pts}=${m[1].replace(",", ".")}${m[2].toLowerCase()}`);
    else segs.push(`${(l.label || "").trim().replace(/[=\s]+/g, "_").slice(0, 12) || `L${++n}`}=${pts}`);
  }
  const photo = path.join(boardDir(board), c.original);
  console.log(`\n${img.id}  ${photo}  ${ow}x${oh}px  ${JSON.stringify(c.caption || "")}`);
  for (const r of refs) console.log(`  ref  ${r}`);
  for (const s of segs) console.log(`  seg  ${s}`);
  if (opt.dry) continue;
  if (!refs.length) { console.log("  → no reference: write a known length (e.g. 30cm) next to one line"); continue; }
  if (!segs.length) { console.log("  → only references; draw the lines to measure"); continue; }
  const args = [path.join(HERE, "measure.py"), photo, ...refs.flatMap((r) => ["--ref", r]), ...segs.flatMap((s) => ["--seg", s]), "--click-px", String(opt["click-px"] || 3)];
  console.log(execFileSync("python3", args, { encoding: "utf8" }).replace(/^/gm, "  "));
}
