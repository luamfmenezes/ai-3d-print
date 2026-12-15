#!/usr/bin/env node
// Slice a model for the Ender-3 V3 KE with the OrcaSlicer CLI using the Creality Print presets, add the
// thumbnails the printer screen wants, and render a preview of the G-code. Does NOT send anything.
//
//   node tools/print/prepare_for_print.mjs <model.stl> [more.stl ...] [options]
//     --profile liso|rapido|rapido-liso|<file.json>   process overrides (tools/print/profiles/)
//     --set key=value                                  extra process override (repeatable), e.g. --set wall_loops=4
//     --process "<preset>"   default "0.20mm Standard @Creality Ender-3 V3 KE 0.4 nozzle"
//     --filament "<preset>"  default "Ender-PLA Cinza @Creality Ender-3 V3 KE 0.4 nozzle"
//     --out <dir>            default: next to the first model;  --name <base> default: first model's name
//     --no-arrange           keep the model's own XY position (default: arrange on the bed)
//
// Writes <out>/<name>.gcode and <name>-fatiado.png, prints time, filament, layers, height.
// Next step (only after the user approved the preview): node tools/print/print.mjs send <gcode> --yes
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { flatten } from "./flatten_presets.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const HELPERS = path.join(HERE, "..", "helpers");
const ORCA = process.env.ORCA_SLICER || "/Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer";
const MACHINE = "Creality Ender-3 V3 KE 0.4 nozzle";
const BED = { x: 220, y: 220, z: 240 };

const argv = process.argv.slice(2), models = [], opt = { set: [] };
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a === "--set") opt.set.push(argv[++i]);
  else if (a.startsWith("--no-")) opt[a.slice(5)] = false;
  else if (a.startsWith("--")) opt[a.slice(2)] = argv[++i];
  else models.push(path.resolve(a));
}
if (!models.length) {
  console.log(fs.readFileSync(fileURLToPath(import.meta.url), "utf8").split("\n").filter((l) => l.startsWith("//")).join("\n"));
  process.exit(1);
}
for (const m of models) if (!fs.existsSync(m)) throw new Error("not found: " + m);

// ---- presets
const overrides = {};
if (opt.profile) {
  const f = fs.existsSync(opt.profile) ? opt.profile : path.join(HERE, "profiles", `${opt.profile}.json`);
  Object.assign(overrides, JSON.parse(fs.readFileSync(f, "utf8")));
}
for (const kv of opt.set) { const [k, ...v] = kv.split("="); overrides[k] = v.join("="); }

const work = fs.mkdtempSync(path.join(os.tmpdir(), "prepare-print-"));
const files = {
  machine: flatten("machine", MACHINE),
  process: flatten("process", opt.process || "0.20mm Standard @Creality Ender-3 V3 KE 0.4 nozzle", overrides),
  filament: flatten("filament", opt.filament || "Ender-PLA Cinza @Creality Ender-3 V3 KE 0.4 nozzle"),
};
for (const [k, v] of Object.entries(files)) fs.writeFileSync(path.join(work, `${k}.json`), JSON.stringify(v, null, 1));

// ---- slice
const sliceDir = path.join(work, "out");
fs.mkdirSync(sliceDir);
const args = [
  "--load-settings", `${path.join(work, "machine.json")};${path.join(work, "process.json")}`,
  "--load-filaments", path.join(work, "filament.json"),
  ...(opt.arrange === false ? [] : ["--arrange", "1"]), "--orient", "0", "--slice", "0", "--outputdir", sliceDir, ...models,
];
try {
  execFileSync(ORCA, args, { stdio: ["ignore", "pipe", "pipe"], timeout: 600000 });
} catch (e) {
  console.error(String(e.stdout || "").slice(-2000), String(e.stderr || "").slice(-2000));
  throw new Error("OrcaSlicer failed (see output above); work dir: " + work);
}
const produced = fs.readdirSync(sliceDir).filter((f) => f.endsWith(".gcode"));
if (!produced.length) throw new Error("OrcaSlicer wrote no .gcode; work dir: " + work);

const outDir = path.resolve(opt.out || path.dirname(models[0]));
const name = opt.name || path.basename(models[0]).replace(/\.[^.]+$/, "");
const gcodePath = path.join(outDir, `${name}.gcode`);
let gcode = fs.readFileSync(path.join(sliceDir, produced[0]), "utf8");

// ---- thumbnails (the KE screen shows "no geometry data" without them)
if (!gcode.includes("; thumbnail begin")) {
  const blocks = [];
  for (const size of [96, 300]) {
    const png = path.join(work, `thumb${size}.png`);
    try {
      execFileSync("python3", [path.join(HELPERS, "generate_preview_from_mesh.py"), models[0], "--thumb", png, "--thumb-size", String(size), "--units", "mm"], { stdio: "pipe" });
    } catch { console.warn(`warning: no thumbnail (could not render ${path.basename(models[0])})`); break; }
    const b64 = fs.readFileSync(png).toString("base64");
    const lines = b64.match(/.{1,78}/g).map((l) => `; ${l}`);
    blocks.push(`; thumbnail begin ${size}x${size} ${b64.length}\n${lines.join("\n")}\n; thumbnail end\n;`);
  }
  if (blocks.length) {
    const marker = "; HEADER_BLOCK_END";
    const block = `\n;\n; THUMBNAIL_BLOCK_START\n${blocks.join("\n")}\n; THUMBNAIL_BLOCK_END\n`;
    gcode = gcode.includes(marker) ? gcode.replace(marker, marker + block) : block + gcode;
  }
}
fs.mkdirSync(outDir, { recursive: true });
fs.writeFileSync(gcodePath, gcode);

// ---- summary + checks
const grab = (re) => (gcode.match(re) || [])[1];
const info = {
  gcode: gcodePath,
  time: grab(/; estimated printing time \(normal mode\) = (.+)/),
  filament_g: Number(grab(/; total filament used \[g\] = ([\d.]+)/) || grab(/; filament used \[g\] = ([\d.]+)/)),
  layers: Number(grab(/; total layer number: (\d+)/)),
  max_z_mm: Number(grab(/; max_z_height: ([\d.]+)/)),
  process: files.process.name, filament: files.filament.name, overrides,
};
const warn = [];
if (info.max_z_mm > BED.z) warn.push(`too tall: ${info.max_z_mm} mm > ${BED.z} mm`);
if (!gcode.includes("; thumbnail begin")) warn.push("no thumbnail in G-code");
const preview = path.join(outDir, `${name}-fatiado.png`);
try {
  execFileSync("python3", [path.join(HELPERS, "generate_preview_from_gcode.py"), gcodePath, preview, name], { stdio: "pipe" });
  info.preview = preview;
} catch (e) { warn.push("preview failed: " + String(e.stderr || e.message).slice(0, 200)); }
if (warn.length) info.warnings = warn;
fs.rmSync(work, { recursive: true, force: true });
console.log(JSON.stringify(info, null, 1));
console.log(`\nShow the preview to the user. After their OK: node tools/print/print.mjs send "${gcodePath}" --yes`);
