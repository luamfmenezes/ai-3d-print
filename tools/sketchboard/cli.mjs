#!/usr/bin/env node
// Sketchboard CLI — how Claude draws on the shared board. Writes boards/<board>/scene.json;
// the open browser picks changes up live. Claude's elements default to violet (#7048e8).
//
//   node cli.mjs boards                                 list boards
//   node cli.mjs uploads                                phone photos/scans on this board (original file, size, element id)
//   node cli.mjs list                                   elements with bounds (scene coords)
//   node cli.mjs snapshot                               path + coordinate mapping of the latest PNG
//   node cli.mjs image <file> [--x --y --w]             place an image (default: right of existing content)
//   node cli.mjs text "hello" --x 10 --y 20 [--size 20]
//   node cli.mjs rect|ellipse --x --y --w --h [--fill "#ffec99"]
//   node cli.mjs arrow --from x,y --to x,y [--label "text"]
//   node cli.mjs line --points "x,y x,y x,y" [--closed]
//   node cli.mjs dim "55mm" --from x,y --to x,y [--size 20]   measure line |— 55mm —| (label bound to the line)
//   node cli.mjs draw spec.json | -                    a whole diagram at once (see README "draw spec")
//   node cli.mjs delete <id...> | --author claude
//   node cli.mjs clear [--author claude]
// Common: --board <name> (default main)  --color "#e03131"  --px  (coords are pixels in snapshot.png)
//         --width <stroke>  --dashed

import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { readScene, writeScene, boardDir, saveFile, mimeFromPath, listBoards } from "./lib.mjs";

// ---- args
const argv = process.argv.slice(2);
const cmd = argv[0];
const pos = [], opt = {};
for (let i = 1; i < argv.length; i++) {
  if (argv[i].startsWith("--")) {
    const k = argv[i].slice(2);
    if (i + 1 < argv.length && !argv[i + 1].startsWith("--")) opt[k] = argv[++i]; else opt[k] = true;
  } else pos.push(argv[i]);
}
const board = String(opt.board || "main").replace(/[^a-zA-Z0-9_-]/g, "") || "main";
const DEFAULT_COLOR = "#7048e8";
const color = () => opt.color || DEFAULT_COLOR; // read at call time so `draw` items can override
const num = (v, d) => (v === undefined || v === true ? d : Number(v));

// ---- coordinate mapping (--px: coordinates given as pixels in snapshot.png)
let snapMeta = null;
try { snapMeta = JSON.parse(fs.readFileSync(path.join(boardDir(board), "snapshot.json"), "utf8")); } catch {}
function P(x, y) {
  if (!opt.px) return [x, y];
  if (!snapMeta) throw new Error("--px needs boards/<board>/snapshot.json (open the board in the browser first)");
  return [snapMeta.minX - snapMeta.padding + x / snapMeta.scale, snapMeta.minY - snapMeta.padding + y / snapMeta.scale];
}
const L = (len) => (opt.px && snapMeta ? len / snapMeta.scale : len); // lengths
const pair = (s) => s.split(",").map(Number);

// ---- element factory
const rnd = () => crypto.randomInt(1, 2 ** 31 - 1);
const id = () => crypto.randomBytes(10).toString("base64url");
function base(type, x, y, w, h, extra = {}) {
  return {
    id: id(), type, x, y, width: w, height: h, angle: 0,
    strokeColor: color(), backgroundColor: opt.fill || "transparent", fillStyle: "solid",
    strokeWidth: num(opt.width, 2), strokeStyle: opt.dashed ? "dashed" : "solid", roughness: num(opt.roughness, 1), opacity: num(opt.opacity, 100),
    groupIds: [], frameId: null, roundness: null, seed: rnd(), version: 1, versionNonce: rnd(), isDeleted: false,
    boundElements: null, updated: Date.now(), link: null, locked: false, customData: { author: "claude" }, ...extra,
  };
}
const textSize = (text, size) => {
  const lines = String(text).split("\n");
  return [Math.max(...lines.map((l) => l.length)) * size * 0.55, lines.length * size * 1.25];
};
function textEl(text, x, y, size = 20, col = color()) {
  const [w, h] = textSize(text, size);
  return base("text", x, y, w, h, {
    strokeColor: col, backgroundColor: "transparent", text, originalText: text, fontSize: size, fontFamily: 1,
    textAlign: "left", verticalAlign: "top", containerId: null, lineHeight: 1.25, autoResize: true,
  });
}
function linear(type, pts, extra = {}) {
  const [x0, y0] = pts[0];
  const rel = pts.map(([x, y]) => [x - x0, y - y0]);
  const xs = rel.map((p) => p[0]), ys = rel.map((p) => p[1]);
  return base(type, x0, y0, Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys), {
    points: rel, lastCommittedPoint: null, startBinding: null, endBinding: null, ...extra,
  });
}

function bounds(els) {
  let a = Infinity, b = Infinity, c = -Infinity, d = -Infinity;
  for (const e of els) {
    if (e.points) for (const [px, py] of e.points) { a = Math.min(a, e.x + px); b = Math.min(b, e.y + py); c = Math.max(c, e.x + px); d = Math.max(d, e.y + py); }
    else { a = Math.min(a, e.x); b = Math.min(b, e.y); c = Math.max(c, e.x + e.width); d = Math.max(d, e.y + e.height); }
  }
  return els.length ? [a, b, c, d] : [0, 0, 0, 0];
}

function imageSize(buf) {
  if (buf.slice(1, 4).toString() === "PNG") return [buf.readUInt32BE(16), buf.readUInt32BE(20)];
  if (buf[0] === 0xff && buf[1] === 0xd8) {
    let i = 2;
    while (i < buf.length) {
      if (buf[i] !== 0xff) { i++; continue; }
      const m = buf[i + 1], len = buf.readUInt16BE(i + 2);
      if (m >= 0xc0 && m <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(m)) return [buf.readUInt16BE(i + 7), buf.readUInt16BE(i + 5)];
      i += 2 + len;
    }
  }
  if (buf.slice(0, 4).toString() === "RIFF" && buf.slice(12, 16).toString() === "VP8X") return [1 + buf.readUIntLE(24, 3), 1 + buf.readUIntLE(27, 3)];
  return [800, 600];
}

// ---- commands
const scene = readScene(board);
const live = () => scene.elements.filter((e) => !e.isDeleted);
const add = (...els) => { scene.elements.push(...els); return els; };
const kill = (e) => Object.assign(e, { isDeleted: true, version: (e.version || 1) + 1, versionNonce: rnd(), updated: Date.now() });
let out;

switch (cmd) {
  case "boards": {
    for (const b of listBoards()) console.log(b);
    process.exit(0);
  }
  case "uploads": {
    const els = live().filter((e) => e.customData?.source === "phone" && e.customData?.original);
    if (!els.length) console.log("no phone uploads on this board");
    for (const e of els) {
      const c = e.customData;
      const size = c.originalSize ? `${c.originalSize[0]}x${c.originalSize[1]}px` : c.kind || "";
      const lens = c.focal35Mm ? ` f35=${c.focal35Mm}mm` : "";
      console.log(`${e.id}  ${e.type.padEnd(5)} ${path.join(boardDir(board), c.original)}  ${size}${lens}  ${JSON.stringify(c.caption || "")}`);
    }
    process.exit(0);
  }
  case "list": {
    for (const e of live()) {
      const [x1, y1, x2, y2] = bounds([e]);
      const who = e.customData?.author === "claude" ? "claude" : "user";
      const extra = e.type === "text" ? JSON.stringify(e.text.slice(0, 60)) : e.type === "image" ? `file=${e.fileId}` : "";
      console.log(`${e.id}  ${e.type.padEnd(9)} ${who.padEnd(6)} [${x1.toFixed(0)},${y1.toFixed(0)} → ${x2.toFixed(0)},${y2.toFixed(0)}] ${e.strokeColor} ${extra}`);
    }
    console.log(`bounds: ${bounds(live()).map((n) => n.toFixed(0)).join(", ")}  (${live().length} elements)`);
    process.exit(0);
  }
  case "snapshot": {
    const dir = boardDir(board);
    console.log(path.join(dir, "snapshot.png"));
    console.log(JSON.stringify(snapMeta, null, 2));
    process.exit(0);
  }
  case "image": {
    const file = pos[0];
    const mimeType = mimeFromPath(file);
    if (!mimeType) throw new Error("unsupported image type: " + file);
    const buf = fs.readFileSync(file);
    const fileId = crypto.createHash("sha1").update(buf).digest("hex");
    saveFile(board, { id: fileId, mimeType, dataURL: `data:${mimeType};base64,${buf.toString("base64")}` });
    const [nw, nh] = imageSize(buf);
    const w = opt.w ? L(num(opt.w)) : Math.min(nw, 1000);
    const h = (w * nh) / nw;
    const [, by1, bx2] = bounds(live());
    const [x, y] = opt.x !== undefined ? P(num(opt.x), num(opt.y, 0)) : [live().length ? bx2 + 80 : 0, live().length ? by1 : 0];
    out = add(base("image", x, y, w, h, { fileId, status: "saved", scale: [1, 1], strokeColor: "transparent", crop: null }));
    if (opt.label) add(textEl(opt.label, x, y - 34, 22));
    break;
  }
  case "text": {
    const [x, y] = P(num(opt.x, 0), num(opt.y, 0));
    out = add(textEl(pos.join(" ").replace(/\\n/g, "\n"), x, y, num(opt.size, 20)));
    break;
  }
  case "rect": case "ellipse": {
    const [x, y] = P(num(opt.x, 0), num(opt.y, 0));
    out = add(base(cmd === "rect" ? "rectangle" : "ellipse", x, y, L(num(opt.w, 100)), L(num(opt.h, 100)),
      cmd === "rect" ? { roundness: { type: 3 } } : {}));
    if (opt.fill) out[0].fillStyle = opt["fill-style"] || "hachure";
    break;
  }
  case "arrow": {
    const a = P(...pair(opt.from)), b = P(...pair(opt.to));
    out = add(linear("arrow", [a, b], { startArrowhead: null, endArrowhead: "arrow", roundness: { type: 2 } }));
    if (opt.label) add(textEl(opt.label, a[0] + (a[0] <= b[0] ? -10 : 10), a[1] - 30, 20));
    break;
  }
  case "dim": {
    // same shape as the board's 📏 tool: arrow with bar heads + bound label (editing the label never resizes it)
    const a = P(...pair(opt.from)), b = P(...pair(opt.to));
    const label = pos.join(" ") || "? mm", size = num(opt.size, 20);
    const line = linear("arrow", [a, b], { startArrowhead: "bar", endArrowhead: "bar", roughness: 0, strokeWidth: num(opt.width, 1),
      roundness: null, customData: { author: "claude", kind: "dimension" } });
    const t = textEl(label, 0, 0, size);
    Object.assign(t, { containerId: line.id, textAlign: "center", verticalAlign: "middle",
      x: (a[0] + b[0]) / 2 - t.width / 2, y: (a[1] + b[1]) / 2 - t.height / 2 });
    line.boundElements = [{ type: "text", id: t.id }];
    out = add(line, t);
    break;
  }
  case "line": {
    const pts = String(opt.points).trim().split(/\s+/).map(pair).map(([x, y]) => P(x, y));
    if (opt.closed) pts.push(pts[0]);
    out = add(linear("line", pts));
    break;
  }
  case "draw": {
    // A whole diagram from one JSON spec (file path or "-" for stdin). Coordinates are local to the
    // diagram; it is placed at `origin` (scene coords) or right of existing content, and grouped.
    const spec = JSON.parse(pos[0] === "-" || !pos[0] ? fs.readFileSync(0, "utf8") : fs.readFileSync(pos[0], "utf8"));
    const items = Array.isArray(spec) ? spec : spec.items;
    const [, by1, bx2] = bounds(live());
    const [ox, oy] = spec.origin ? P(...spec.origin) : live().length ? [bx2 + 150, by1] : [0, 0];
    const at = ([x, y]) => [ox + x, oy + y];
    const groupId = id();
    const made = [];
    const saved = { ...opt };
    const push = (...els) => { for (const e of els) { e.groupIds = spec.group === false ? [] : [groupId]; made.push(e); } };
    if (spec.title) push(textEl(spec.title, ox, oy - 50, 28));
    for (const it of items) {
      Object.assign(opt, { color: it.color, fill: it.fill, dashed: it.dashed, width: it.width, opacity: it.opacity, roughness: it.roughness });
      const t = it.t || it.type;
      if (t === "rect" || t === "ellipse" || t === "diamond") {
        const [x, y] = at([it.x || 0, it.y || 0]), w = it.w ?? 100, h = it.h ?? 100;
        const el = base(t === "rect" ? "rectangle" : t, x, y, w, h, t === "rect" ? { roundness: { type: 3 } } : {});
        if (it.fill) el.fillStyle = it.fillStyle || "solid";
        push(el);
        if (it.text) { const s = it.size || 20, [tw, th] = textSize(it.text, s); push(textEl(it.text, x + (w - tw) / 2, y + (h - th) / 2, s)); }
      } else if (t === "text") {
        const [x, y] = at([it.x || 0, it.y || 0]);
        push(textEl(it.text, x, y, it.size || 20));
      } else if (t === "arrow" || t === "dim") {
        const a = at(it.from), b = at(it.to);
        const both = t === "dim" || it.both;
        push(linear("arrow", [a, b], { startArrowhead: both ? "arrow" : null, endArrowhead: "arrow", roundness: t === "dim" ? null : { type: 2 } }));
        if (it.label) {
          const s = it.size || (t === "dim" ? 18 : 20), [tw, th] = textSize(it.label, s);
          if (t === "dim") { // label at the middle, above (horizontal) or left (vertical) of the line
            const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
            const horiz = Math.abs(b[0] - a[0]) >= Math.abs(b[1] - a[1]);
            push(textEl(it.label, horiz ? mx - tw / 2 : mx - tw - 10, horiz ? my - th - 6 : my - th / 2, s));
          } else { // callout: label at the tail, on the side away from the head
            const dx = b[0] - a[0], dy = b[1] - a[1];
            const x = Math.abs(dx) >= Math.abs(dy) ? (dx >= 0 ? a[0] - tw - 10 : a[0] + 10) : a[0] - tw / 2;
            const y = Math.abs(dx) >= Math.abs(dy) ? a[1] - th / 2 : dy >= 0 ? a[1] - th - 8 : a[1] + 8;
            push(textEl(it.label, x, y, s));
          }
        }
      } else if (t === "line") {
        const pts = it.points.map(at);
        if (it.closed) pts.push(pts[0]);
        push(linear("line", pts));
      } else if (t === "image") {
        const buf = fs.readFileSync(it.file), mimeType = mimeFromPath(it.file);
        const fileId = crypto.createHash("sha1").update(buf).digest("hex");
        saveFile(board, { id: fileId, mimeType, dataURL: `data:${mimeType};base64,${buf.toString("base64")}` });
        const [nw, nh] = imageSize(buf), w = it.w || Math.min(nw, 800), [x, y] = at([it.x || 0, it.y || 0]);
        push(base("image", x, y, w, (w * nh) / nw, { fileId, status: "saved", scale: [1, 1], strokeColor: "transparent", crop: null }));
      } else throw new Error(`unknown item type: ${t}`);
    }
    Object.keys(opt).forEach((k) => delete opt[k]); Object.assign(opt, saved);
    out = add(...made);
    break;
  }
  case "delete": {
    const ids = new Set(pos.flatMap((p) => p.split(/\s+/)).filter(Boolean));
    out = live().filter((e) => ids.has(e.id) || (opt.author && e.customData?.author === opt.author)).map(kill);
    break;
  }
  case "clear": {
    out = live().filter((e) => !opt.author || e.customData?.author === opt.author).map(kill);
    break;
  }
  default:
    console.log(fs.readFileSync(new URL(import.meta.url), "utf8").split("\n").filter((l) => l.startsWith("//")).join("\n"));
    process.exit(cmd ? 1 : 0);
}

writeScene(board, scene);
for (const e of out || []) console.log(`${cmd} → ${e.id} (${e.type}) at ${e.x.toFixed(0)},${e.y.toFixed(0)} ${e.width.toFixed(0)}x${e.height.toFixed(0)}`);
