// Files sent from the phone. Every upload keeps a full-resolution original in boards/<board>/uploads/
// (photos rotated upright, EXIF such as focal length kept: that is what measurements are taken from).
// Photos also go on the board (a lighter copy), with the caption above them; scans and other files get a note.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { readScene, writeScene, boardDir, saveFile } from "./lib.mjs";
import { makeImage, makeText, boundsOf } from "./elements.mjs";

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const PHOTO = /\.(jpe?g|png|webp|heic|heif|gif)$/i;
const SCAN = /\.(usdz|obj|stl|ply|glb|gltf|3mf|e57|pcd|xyz|pts|zip|mtl)$/i;

const stamp = () => { // local time, e.g. 20261215-143012
  const d = new Date(), p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`;
};
const safeName = (n) => path.basename(String(n)).replace(/[^\w.\-]+/g, "_").slice(-80) || "upload";

export async function ingestUpload(board, { name, caption, buf }) {
  const dir = path.join(boardDir(board), "uploads");
  fs.mkdirSync(dir, { recursive: true });
  const base = `${stamp()}-${safeName(name)}`;

  if (PHOTO.test(name)) {
    const raw = path.join(dir, `.${base}`);
    fs.writeFileSync(raw, buf);
    const stem = base.replace(/\.[^.]+$/, "");
    const original = path.join(dir, `${stem}.jpg`);
    const preview = path.join(dir, `.${stem}.board.jpg`);
    let info;
    try {
      info = JSON.parse(execFileSync("python3", [path.join(ROOT, "photo.py"), raw, original, preview], { encoding: "utf8" }));
    } finally {
      fs.rmSync(raw, { force: true });
    }
    const pbuf = fs.readFileSync(preview);
    fs.rmSync(preview, { force: true });
    const fileId = crypto.createHash("sha1").update(pbuf).digest("hex");
    saveFile(board, { id: fileId, mimeType: "image/jpeg", dataURL: `data:image/jpeg;base64,${pbuf.toString("base64")}` });

    const scene = readScene(board);
    const live = scene.elements.filter((e) => !e.isDeleted);
    const [, by1, bx2] = boundsOf(live);
    const w = 900, h = (w * info.preview[1]) / info.preview[0];
    const x = live.length ? bx2 + 80 : 0, y = live.length ? by1 : 0;
    const rel = path.relative(boardDir(board), original);
    const meta = { author: "user", source: "phone", original: rel, originalSize: info.size, focalMm: info.focal_mm, focal35Mm: info.focal_35mm, caption };
    const img = makeImage(fileId, x, y, w, h, { customData: meta, strokeColor: "transparent" });
    const label = makeText(`📱 ${caption || name}  (${new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })})`, x, y - 34, 22, "#1971c2");
    label.customData = { author: "user", source: "phone" };
    scene.elements.push(img, label);
    writeScene(board, scene); // the file watcher pushes it to open browsers
    return { ok: true, kind: "photo", original: rel, size: info.size, element: img.id };
  }

  const file = path.join(dir, base);
  fs.writeFileSync(file, buf);
  const rel = path.relative(boardDir(board), file);
  const kind = SCAN.test(name) ? "scan" : "file";
  const scene = readScene(board);
  const live = scene.elements.filter((e) => !e.isDeleted);
  const [, by1, bx2] = boundsOf(live);
  const note = makeText(`${kind === "scan" ? "🧊 3D scan" : "📎 file"}: ${rel}  (${(buf.length / 1e6).toFixed(1)} MB)${caption ? `\n${caption}` : ""}`,
    live.length ? bx2 + 80 : 0, live.length ? by1 : 0, 22, "#1971c2");
  note.customData = { author: "user", source: "phone", original: rel, kind, caption };
  scene.elements.push(note);
  writeScene(board, scene);
  return { ok: true, kind, original: rel, bytes: buf.length };
}
