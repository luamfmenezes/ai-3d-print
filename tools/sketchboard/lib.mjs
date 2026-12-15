// Shared storage helpers used by the server and the CLI.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.dirname(fileURLToPath(import.meta.url));
export const BOARDS_DIR = process.env.SKETCHBOARD_DIR || path.join(ROOT, "boards");

const EXT = { "image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif", "image/svg+xml": "svg" };
const MIME = Object.fromEntries(Object.entries(EXT).map(([m, e]) => [e, m]));
MIME.jpeg = "image/jpeg";

export function boardDir(board) {
  const dir = path.join(BOARDS_DIR, board);
  fs.mkdirSync(path.join(dir, "files"), { recursive: true });
  return dir;
}

export function listBoards() {
  if (!fs.existsSync(BOARDS_DIR)) return [];
  return fs.readdirSync(BOARDS_DIR, { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name);
}

export function readScene(board) {
  try {
    const s = JSON.parse(fs.readFileSync(path.join(boardDir(board), "scene.json"), "utf8"));
    return { type: "excalidraw", version: 2, elements: [], appState: {}, ...s };
  } catch {
    return { type: "excalidraw", version: 2, source: "sketchboard", elements: [], appState: { viewBackgroundColor: "#ffffff" } };
  }
}

/** Atomic write; returns the exact string written. */
export function writeScene(board, scene) {
  const dir = boardDir(board);
  const content = JSON.stringify({ ...scene, type: "excalidraw", version: 2, source: "sketchboard" }, null, 1);
  const tmp = path.join(dir, `scene.json.${process.pid}.tmp`);
  fs.writeFileSync(tmp, content);
  fs.renameSync(tmp, path.join(dir, "scene.json"));
  return content;
}

/** Merge two element lists by id: the higher `version` wins (ties: lower versionNonce, like Excalidraw). */
export function mergeElements(a = [], b = []) {
  const byId = new Map();
  const order = [];
  for (const el of [...a, ...b]) {
    const prev = byId.get(el.id);
    if (!prev) { byId.set(el.id, el); order.push(el.id); continue; }
    const v1 = prev.version ?? 0, v2 = el.version ?? 0;
    if (v2 > v1 || (v2 === v1 && (el.versionNonce ?? 0) < (prev.versionNonce ?? 0))) byId.set(el.id, el);
  }
  // keep z-order from the incoming list (b) where possible, append the rest
  const bIds = b.map((e) => e.id);
  const seen = new Set(bIds);
  const rest = order.filter((id) => !seen.has(id));
  // elements only in `a` (e.g. added by Claude meanwhile) go on top
  return [...bIds, ...rest].map((id) => byId.get(id));
}

export function readFiles(board, only = null) {
  const dir = path.join(boardDir(board), "files");
  const out = {};
  for (const name of fs.readdirSync(dir)) {
    const ext = path.extname(name).slice(1).toLowerCase();
    const mimeType = MIME[ext];
    if (!mimeType) continue;
    const id = path.basename(name, path.extname(name));
    if (only && !only.has(id)) continue;
    const st = fs.statSync(path.join(dir, name));
    out[id] = { id, mimeType, created: st.mtimeMs, dataURL: `data:${mimeType};base64,${fs.readFileSync(path.join(dir, name)).toString("base64")}` };
  }
  return out;
}

export function saveFile(board, { id, mimeType, dataURL }) {
  if (!id || !dataURL) return null;
  const safeId = String(id).replace(/[^a-zA-Z0-9_-]/g, "");
  const ext = EXT[mimeType] || "png";
  const file = path.join(boardDir(board), "files", `${safeId}.${ext}`);
  if (fs.existsSync(file)) return null;
  fs.writeFileSync(file, Buffer.from(dataURL.split(",")[1], "base64"));
  return path.basename(file);
}

export function mimeFromPath(p) {
  return MIME[path.extname(p).slice(1).toLowerCase()];
}
