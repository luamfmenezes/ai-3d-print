#!/usr/bin/env node
// Bridge to the running SolidCraft app (started with `--control 7878`) through its MCP server.
//
//   node sc.mjs tools                          list MCP tools
//   node sc.mjs call <tool> '<json args>'|@file.json  call a tool, print text output, save images to --img-dir
//   node sc.mjs shot [--board main] [--label "..."] [--x --y --w] ['<screenshot json args>']
//        render the live model (default {source:model}; pass '{"source":"window"}' for the full app window)
//        and place it on the sketchboard
//
// Env: SOLIDCRAFT_PORT (default 7878)

import { spawn, execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const CLI = "/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli";
const PORT = process.env.SOLIDCRAFT_PORT || "7878";

const argv = process.argv.slice(2);
const opt = {}, pos = [];
for (let i = 0; i < argv.length; i++) {
  if (argv[i].startsWith("--")) { const k = argv[i].slice(2); opt[k] = argv[i + 1] && !argv[i + 1].startsWith("--") ? argv[++i] : true; }
  else pos.push(argv[i]);
}

function client() {
  const p = spawn(CLI, ["mcp", "--connect", `127.0.0.1:${PORT}`, "--allow-any-path"], { stdio: ["pipe", "pipe", "pipe"] });
  let buf = "", nextId = 1;
  const waiting = new Map();
  p.stdout.on("data", (d) => {
    buf += d;
    let i;
    while ((i = buf.indexOf("\n")) >= 0) {
      const line = buf.slice(0, i); buf = buf.slice(i + 1);
      if (!line.trim()) continue;
      try { const m = JSON.parse(line); if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); } } catch {}
    }
  });
  let err = ""; p.stderr.on("data", (d) => (err += d));
  const req = (method, params) => new Promise((res, rej) => {
    const id = nextId++;
    waiting.set(id, (m) => (m.error ? rej(new Error(JSON.stringify(m.error))) : res(m.result)));
    p.stdin.write(JSON.stringify({ jsonrpc: "2.0", id, method, params }) + "\n");
  });
  const notify = (method, params) => p.stdin.write(JSON.stringify({ jsonrpc: "2.0", method, params }) + "\n");
  return {
    async init() {
      await req("initialize", { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "sketchboard", version: "1" } });
      notify("notifications/initialized", {});
    },
    req, close: () => p.kill(), stderr: () => err,
  };
}

function printResult(result, imgDir) {
  const images = [];
  for (const c of result.content || []) {
    if (c.type === "text") console.log(c.text);
    else if (c.type === "image") {
      fs.mkdirSync(imgDir, { recursive: true });
      const ext = c.mimeType === "image/jpeg" ? "jpg" : "png";
      const f = path.join(imgDir, `solidcraft-${Date.now()}-${images.length}.${ext}`);
      fs.writeFileSync(f, Buffer.from(c.data, "base64"));
      images.push(f);
      console.log(`[image saved] ${f}`);
    }
  }
  if (result.isError) process.exitCode = 1;
  return images;
}

const c = client();
try {
  await c.init();
  const cmd = pos[0];
  const imgDir = opt["img-dir"] || path.join(ROOT, "shots");
  if (cmd === "tools") {
    const { tools } = await c.req("tools/list", {});
    for (const t of tools) console.log(`${t.name}: ${(t.description || "").split("\n")[0].slice(0, 160)}`);
  } else if (cmd === "schema") {
    const { tools } = await c.req("tools/list", {});
    console.log(JSON.stringify(tools.find((t) => t.name === pos[1]), null, 2));
  } else if (cmd === "call") {
    printResult(await c.req("tools/call", { name: pos[1], arguments: JSON.parse(pos[2]?.startsWith("@") ? fs.readFileSync(pos[2].slice(1), "utf8") : pos[2] || "{}") }), imgDir);
  } else if (cmd === "shot") {
    const imgs = printResult(await c.req("tools/call", { name: "screenshot", arguments: JSON.parse(pos[1] || '{"source":"model","width":1600,"height":1000}') }), imgDir);
    if (!imgs.length) throw new Error("screenshot returned no image");
    const args = ["image", imgs[0], "--board", opt.board || "main"];
    for (const k of ["label", "x", "y", "w"]) if (opt[k] !== undefined) args.push(`--${k}`, String(opt[k]));
    console.log(execFileSync("node", [path.join(ROOT, "cli.mjs"), ...args], { encoding: "utf8" }).trim());
  } else {
    console.log(fs.readFileSync(fileURLToPath(import.meta.url), "utf8").split("\n").filter((l) => l.startsWith("//")).join("\n"));
  }
} catch (e) {
  console.error("error:", e.message, "\n", c.stderr().slice(-800));
  process.exitCode = 1;
} finally {
  c.close();
}
