// Sketchboard server — shared drawing board between you (browser) and Claude (CLI / files).
// State lives on disk in boards/<name>/ so refreshing the browser never loses anything.
//
//   boards/<name>/scene.json     elements + appState (Excalidraw format, merged by element version)
//   boards/<name>/files/<id>.*   embedded images (screenshots, renders, ...)
//   boards/<name>/snapshot.png   auto-exported PNG of the whole board (for Claude to look at)
//   boards/<name>/snapshot.json  mapping from snapshot pixels -> scene coordinates
//
//   boards/<name>/uploads/       full-resolution originals sent from the phone (photos upright, scans as-is)
//
// Phone access: the server also listens on the LAN. Requests that do not come from this Mac need the
// token in .phone-token (it is inside the QR code / phone link), so nobody else on the Wi-Fi can use it.
//
// Usage: node server.mjs [--port 4747] [--local-only]

import http from "node:http";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";
import QRCode from "qrcode";
import { mergeElements, readScene, writeScene, boardDir, listBoards, readFiles, saveFile, BOARDS_DIR } from "./lib.mjs";
import { ingestUpload } from "./uploads.mjs";

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const PORT = Number(process.argv[process.argv.indexOf("--port") + 1]) || Number(process.env.PORT) || 4747;

const LOCAL_ONLY = process.argv.includes("--local-only");

// ---- phone access token + LAN address ------------------------------------------
const TOKEN_FILE = path.join(ROOT, ".phone-token");
if (!fs.existsSync(TOKEN_FILE)) fs.writeFileSync(TOKEN_FILE, crypto.randomBytes(12).toString("base64url"));
const TOKEN = fs.readFileSync(TOKEN_FILE, "utf8").trim();
function lanIP() {
  const ifs = os.networkInterfaces();
  const order = ["en0", "en1", ...Object.keys(ifs)];
  for (const name of order) for (const a of ifs[name] || []) if (a.family === "IPv4" && !a.internal && !a.address.startsWith("169.254.")) return a.address;
  return null;
}
const phoneURL = (board) => { const ip = lanIP(); return ip ? `http://${ip}:${PORT}/phone?board=${encodeURIComponent(board)}&t=${TOKEN}` : null; };
const isLocal = (req) => ["127.0.0.1", "::1", "::ffff:127.0.0.1"].includes(req.socket.remoteAddress);

const STATIC = {
  "/": ["public/index.html", "text/html"],
  "/app.js": ["public/app.js", "text/javascript"],
  "/phone": ["public/phone.html", "text/html"],
  "/phone.js": ["public/phone.js", "text/javascript"],
  "/vendor/react.js": ["node_modules/react/umd/react.production.min.js", "text/javascript"],
  "/vendor/react-dom.js": ["node_modules/react-dom/umd/react-dom.production.min.js", "text/javascript"],
  "/vendor/excalidraw.js": ["node_modules/@excalidraw/excalidraw/dist/excalidraw.production.min.js", "text/javascript"],
};
const MIME = { ".js": "text/javascript", ".css": "text/css", ".woff2": "font/woff2", ".json": "application/json", ".png": "image/png" };

// ---- live update channel (SSE) -------------------------------------------------
const clients = new Map(); // board -> Set<res>
function broadcast(board, payload) {
  for (const res of clients.get(board) || []) res.write(`data: ${JSON.stringify(payload)}\n\n`);
}

// Watch boards dir: when Claude (or anything else) edits scene.json, push to browsers.
// Every broadcast carries `rev` (bumped on each change) and `from` (the clientId that caused it, if any), so a
// browser never re-applies its own save — that echo used to redraw the board while the user was drawing.
const lastWritten = new Map(); // board -> content string we wrote ourselves
const ownFiles = new Set();    // "<board>/files/<name>" written by a PUT (the browser already has them)
const revs = new Map();        // board -> revision counter
const bumpRev = (board) => { const r = (revs.get(board) || 0) + 1; revs.set(board, r); return r; };
const watchTimers = new Map();
fs.mkdirSync(BOARDS_DIR, { recursive: true });
fs.watch(BOARDS_DIR, { recursive: true }, (_ev, file) => {
  if (!file) return;
  const parts = file.split(path.sep);
  const board = parts[0];
  if (!(parts[1] === "scene.json" || parts[1] === "files")) return;
  if (parts[1] === "files" && (!parts[2] || ownFiles.has(`${board}/files/${parts[2]}`))) return;
  clearTimeout(watchTimers.get(board));
  watchTimers.set(board, setTimeout(() => {
    let content = "";
    try { content = fs.readFileSync(path.join(boardDir(board), "scene.json"), "utf8"); } catch {}
    if (parts[1] === "scene.json" && content === lastWritten.get(board)) return; // our own write
    lastWritten.set(board, content);
    broadcast(board, { type: "scene-changed", rev: bumpRev(board), from: null });
  }, 120));
});

// ---- helpers -------------------------------------------------------------------
function body(req, limit = 200 * 1024 * 1024) {
  return new Promise((resolve, reject) => {
    const chunks = []; let size = 0;
    req.on("data", (c) => { size += c.length; if (size > limit) { reject(new Error("too large")); req.destroy(); } else chunks.push(c); });
    req.on("end", () => resolve(Buffer.concat(chunks)));
    req.on("error", reject);
  });
}
function json(res, code, obj) { res.writeHead(code, { "content-type": "application/json" }); res.end(JSON.stringify(obj)); }
const safeBoard = (b) => (b || "main").replace(/[^a-zA-Z0-9_-]/g, "") || "main";

// ---- server --------------------------------------------------------------------
http.createServer(async (req, res) => {
  const url = new URL(req.url, "http://x");
  const board = safeBoard(url.searchParams.get("board"));
  try {
    const open = !url.pathname.startsWith("/api/"); // pages and scripts hold no data; every API call needs the token
    if (!open && !isLocal(req) && url.searchParams.get("t") !== TOKEN) return json(res, 403, { error: "open the link from the QR code (missing token)" });
    if (STATIC[url.pathname]) {
      const [file, type] = STATIC[url.pathname];
      res.writeHead(200, { "content-type": type, "cache-control": "no-cache" });
      return fs.createReadStream(path.join(ROOT, file)).pipe(res);
    }
    if (url.pathname.startsWith("/vendor/excalidraw-assets/")) {
      const rel = url.pathname.replace("/vendor/", "");
      const file = path.join(ROOT, "node_modules/@excalidraw/excalidraw/dist", rel);
      if (!file.startsWith(path.join(ROOT, "node_modules")) || !fs.existsSync(file)) return json(res, 404, {});
      res.writeHead(200, { "content-type": MIME[path.extname(file)] || "application/octet-stream", "cache-control": "max-age=86400" });
      return fs.createReadStream(file).pipe(res);
    }

    if (url.pathname === "/api/boards") return json(res, 200, listBoards());

    // phone link + QR code (only handed out to this Mac)
    if (url.pathname === "/api/phone-link") {
      if (!isLocal(req)) return json(res, 403, {});
      const link = phoneURL(board);
      const qr = link ? await QRCode.toString(link, { type: "svg", margin: 1, width: 260 }) : null;
      return json(res, 200, { url: link, qr, ip: lanIP(), localOnly: LOCAL_ONLY });
    }

    // latest board picture (the phone shows it, so Claude's questions on the board reach the phone too)
    if (url.pathname === "/api/snapshot.png") {
      const f = path.join(boardDir(board), "snapshot.png");
      if (!fs.existsSync(f)) return json(res, 404, { error: "no snapshot yet: open the board on the Mac once" });
      res.writeHead(200, { "content-type": "image/png", "cache-control": "no-store" });
      return fs.createReadStream(f).pipe(res);
    }

    // phone upload: one file per request, raw body. Photos → board image + upright original; scans → uploads/ + note
    if (url.pathname === "/api/upload" && req.method === "POST") {
      const buf = await body(req, 400 * 1024 * 1024);
      const result = await ingestUpload(board, {
        name: url.searchParams.get("name") || "upload", caption: url.searchParams.get("caption") || "", buf,
      });
      return json(res, 200, result);
    }

    if (url.pathname === "/api/uploads") {
      const dir = path.join(boardDir(board), "uploads");
      const files = fs.existsSync(dir) ? fs.readdirSync(dir).filter((f) => !f.startsWith(".")).sort().reverse() : [];
      return json(res, 200, files.map((f) => ({ name: f, bytes: fs.statSync(path.join(dir, f)).size })));
    }

    if (url.pathname === "/api/scene" && req.method === "GET") {
      // ?files=none → no images; ?files=id1,id2 → only those (the browser asks only for images it lacks)
      const scene = readScene(board);
      const want = url.searchParams.get("files");
      const files = want === "none" ? {} : readFiles(board, want ? new Set(want.split(",")) : null);
      return json(res, 200, { ...scene, files, rev: revs.get(board) || 0 });
    }

    if (url.pathname === "/api/scene" && req.method === "PUT") {
      const incoming = JSON.parse((await body(req)).toString("utf8"));
      for (const f of Object.values(incoming.files || {})) { const name = saveFile(board, f); if (name) ownFiles.add(`${board}/files/${name}`); }
      const current = readScene(board);
      const merged = {
        ...current,
        elements: mergeElements(current.elements, incoming.elements || []),
        appState: { ...current.appState, ...(incoming.appState || {}) },
      };
      const content = writeScene(board, merged);
      const changed = content !== lastWritten.get(board);
      lastWritten.set(board, content);
      const rev = changed ? bumpRev(board) : revs.get(board) || 0;
      // Tell *other* tabs that something changed (the sender skips it by `from`).
      if (changed) for (const c of clients.get(board) || []) if (c.clientId !== incoming.clientId) c.write(`data: ${JSON.stringify({ type: "scene-changed", rev, from: incoming.clientId })}\n\n`);
      return json(res, 200, { ok: true, count: merged.elements.length, rev });
    }

    if (url.pathname === "/api/snapshot" && req.method === "POST") {
      const buf = await body(req);
      const dir = boardDir(board);
      fs.writeFileSync(path.join(dir, "snapshot.png.tmp"), buf);
      fs.renameSync(path.join(dir, "snapshot.png.tmp"), path.join(dir, "snapshot.png"));
      const meta = url.searchParams.get("meta");
      if (meta) fs.writeFileSync(path.join(dir, "snapshot.json"), JSON.stringify({ ...JSON.parse(meta), updatedAt: new Date().toISOString() }, null, 2));
      broadcast(board, { type: "snapshot" }); // phones refresh their picture of the board
      return json(res, 200, { ok: true });
    }

    if (url.pathname === "/api/events") {
      res.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-cache", connection: "keep-alive" });
      res.clientId = url.searchParams.get("clientId");
      if (!clients.has(board)) clients.set(board, new Set());
      clients.get(board).add(res);
      const ping = setInterval(() => res.write(": ping\n\n"), 25000);
      req.on("close", () => { clearInterval(ping); clients.get(board).delete(res); });
      return res.write(`data: ${JSON.stringify({ type: "hello" })}\n\n`);
    }

    json(res, 404, { error: "not found" });
  } catch (e) {
    console.error(e);
    json(res, 500, { error: String(e.message || e) });
  }
}).listen(PORT, LOCAL_ONLY ? "127.0.0.1" : "0.0.0.0", () => {
  console.log(`Sketchboard running → http://localhost:${PORT}   (boards in ${BOARDS_DIR})`);
  if (!LOCAL_ONLY) console.log(`Phone (same Wi-Fi) → ${phoneURL("main") || "no LAN address found"}`);
});
