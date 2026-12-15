// Flatten Creality Print presets (resolve the `inherits` chain) into standalone JSON for the OrcaSlicer CLI.
// usage: node flatten_presets.mjs <machine|process|filament> "<preset name>" <out.json> [overrides.json]
// also importable: flatten(kind, name, overrides) -> object
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const BASE = path.join(process.env.HOME, "Library/Application Support/Creality/Creality Print/7.3");

export function flatten(kind, name, overrides = {}) {
  const dirs = [path.join(BASE, "user/default", kind), path.join(BASE, "system/Creality", kind)];
  const index = new Map();
  for (const d of dirs) {
    if (!fs.existsSync(d)) continue;
    for (const f of fs.readdirSync(d)) {
      if (!f.endsWith(".json")) continue;
      try {
        const j = JSON.parse(fs.readFileSync(path.join(d, f), "utf8"));
        const n = j.name || f.replace(/\.json$/, "");
        if (!index.has(n)) index.set(n, j);
      } catch {}
    }
  }
  const resolve = (n, seen = new Set()) => {
    const j = index.get(n);
    if (!j) throw new Error(`preset not found: ${kind}/${n}  (Creality Print 7.3 presets in ${BASE})`);
    if (seen.has(n)) throw new Error("inherits cycle: " + n);
    seen.add(n);
    return { ...(j.inherits ? resolve(j.inherits, seen) : {}), ...j };
  };
  const r = resolve(name);
  delete r.inherits;
  r.from = "User";
  return Object.assign(r, overrides);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [kind, name, out, ovr] = process.argv.slice(2);
  if (!out) { console.log("usage: node flatten_presets.mjs <machine|process|filament> \"<preset name>\" <out.json> [overrides.json]"); process.exit(1); }
  const r = flatten(kind, name, ovr ? JSON.parse(fs.readFileSync(ovr, "utf8")) : {});
  fs.writeFileSync(out, JSON.stringify(r, null, 1));
  console.log(kind, name, "->", out, Object.keys(r).length, "keys");
}
