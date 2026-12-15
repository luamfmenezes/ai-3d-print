// Creality Ender-3 V3 KE (stock firmware) access: find it on the LAN, talk to its status websocket (:9999),
// upload G-code to its web UI (:80). Shared by print.mjs.
import fs from "node:fs";
import net from "node:net";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const CACHE = path.join(HERE, ".printer-ip");
export const HOSTNAME = process.env.PRINTER_HOST || "Ender3V3KE-D217.local";
export const GCODE_DIR = "/usr/data/printer_data/gcodes";

export const STATES = { 0: "idle (after boot)", 1: "printing", 2: "finished (part may still be on the bed)", 3: "stopped by error", 4: "idle / stopped" };
export const ERRORS = { 2194: "CR Touch alarm on Z homing (probe pin did not deploy): see how-to-control-3d-print skill" };

const reachable = (ip, port = 9999, ms = 1200) => new Promise((res) => {
  const s = net.connect({ host: ip, port, timeout: ms });
  const done = (ok) => { s.destroy(); res(ok); };
  s.on("connect", () => done(true)).on("timeout", () => done(false)).on("error", () => done(false));
});

function dnsLookup(ms = 4000) {
  return new Promise((res) => {
    const p = spawn("dns-sd", ["-G", "v4", HOSTNAME]);
    let out = "";
    const t = setTimeout(() => { p.kill(); res(null); }, ms);
    p.stdout.on("data", (d) => {
      out += d;
      // "... Add  ... Ender3V3KE-D217.local.  192.168.68.106  120"  -> IP is the second-to-last field
      for (const line of out.split("\n")) {
        const f = line.trim().split(/\s+/);
        if (line.includes(HOSTNAME) && f.length > 2 && /^\d+\.\d+\.\d+\.\d+$/.test(f.at(-2))) { clearTimeout(t); p.kill(); return res(f.at(-2)); }
      }
    });
  });
}

/** Printer IP: $PRINTER_IP, else the cached one if it answers, else mDNS (DHCP changes it after power cycles). */
export async function printerIP() {
  if (process.env.PRINTER_IP) return process.env.PRINTER_IP;
  const cached = fs.existsSync(CACHE) ? fs.readFileSync(CACHE, "utf8").trim() : null;
  if (cached && (await reachable(cached))) return cached;
  const ip = await dnsLookup();
  if (!ip) throw new Error(`printer not found (${HOSTNAME}). Is it on and on the Wi-Fi? Or set PRINTER_IP=...`);
  fs.writeFileSync(CACHE, ip);
  return ip;
}

/** Open the websocket, optionally send commands, collect the merged status for `ms` milliseconds. */
export async function ws({ send = [], ms = 3000, onMessage } = {}) {
  const ip = await printerIP();
  return new Promise((resolve, reject) => {
    const sock = new WebSocket(`ws://${ip}:9999`);
    const st = {};
    const timer = setTimeout(() => { sock.close(); resolve(st); }, ms);
    sock.onopen = () => { for (const m of send) sock.send(typeof m === "string" ? m : JSON.stringify(m)); };
    sock.onmessage = (e) => { try { const j = JSON.parse(e.data); Object.assign(st, j); onMessage?.(j, st); } catch {} };
    sock.onerror = () => { clearTimeout(timer); reject(new Error(`websocket ws://${ip}:9999 failed`)); };
  });
}

export const set = (params) => ({ method: "set", params });
export const get = (params) => ({ method: "get", params });

export function summary(st) {
  const pick = ["state", "printProgress", "printFileName", "nozzleTemp", "targetNozzleTemp", "bedTemp0", "targetBedTemp0", "err", "printJobTime", "printLeftTime", "layer", "TotalLayer"];
  const o = Object.fromEntries(pick.filter((k) => k in st).map((k) => [k, st[k]]));
  if ("state" in o) o.stateText = STATES[o.state] || "?";
  const code = st.err?.errcode ?? st.err?.key;
  if (code && ERRORS[code]) o.errText = ERRORS[code];
  return o;
}

export async function upload(file) {
  const ip = await printerIP();
  const name = path.basename(file);
  const fd = new FormData();
  fd.append("file", new Blob([fs.readFileSync(file)]), name);
  const r = await fetch(`http://${ip}/upload/${encodeURIComponent(name)}`, { method: "POST", body: fd });
  if (!r.ok) throw new Error(`upload failed: HTTP ${r.status}`);
  return `${GCODE_DIR}/${name}`;
}
