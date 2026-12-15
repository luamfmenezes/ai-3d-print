#!/usr/bin/env node
// Control the Ender-3 V3 KE from the Mac (stock firmware: websocket :9999 + web upload :80).
//
//   node tools/print/print.mjs status [--watch]          temps, state, progress, errors
//   node tools/print/print.mjs files                     G-code files on the printer
//   node tools/print/print.mjs upload <file.gcode>       copy to the printer (does not start)
//   node tools/print/print.mjs start <name|file.gcode> --yes [--bed-clear]   start a file already on the printer
//   node tools/print/print.mjs send <file.gcode> --yes [--bed-clear]         upload + start
//   node tools/print/print.mjs home-test                 home X Y Z (no print) and report CR Touch error 2194
//   node tools/print/print.mjs clear-error               cleanErr + BLTOUCH reset
//   node tools/print/print.mjs history | mesh            print history / probed bed mesh
//   node tools/print/print.mjs raw '<json>' [--ms 4000]  send any websocket message, print what comes back
//
// --yes is required to start a print: only pass it after the user approved this exact file.
// state 2 (finished) means the last part may still be on the bed: --bed-clear confirms the user removed it.
// Printer: $PRINTER_IP or found by mDNS ($PRINTER_HOST, default Ender3V3KE-D217.local), cached in .printer-ip.
import fs from "node:fs";
import path from "node:path";
import { ws, set, get, summary, upload, printerIP, GCODE_DIR } from "./printer.mjs";

const argv = process.argv.slice(2);
const cmd = argv[0], pos = [], opt = {};
for (let i = 1; i < argv.length; i++) {
  if (argv[i].startsWith("--")) { const k = argv[i].slice(2); opt[k] = argv[i + 1] && !argv[i + 1].startsWith("--") ? argv[++i] : true; }
  else pos.push(argv[i]);
}
const show = (o) => console.log(JSON.stringify(o, null, 1));

async function guardedStart(remotePath) {
  if (!opt.yes) throw new Error("refusing to start without --yes (the user must approve the print first)");
  const st = summary(await ws({ ms: 2500 }));
  if (st.state === 1) throw new Error(`printer is busy printing ${st.printFileName}`);
  if (st.state === 2 && !opt["bed-clear"]) throw new Error("last print finished: ask the user to clear the bed, then pass --bed-clear");
  if (st.state === 3) console.warn("warning: printer is in error state 3; `clear-error` first if it does not start");
  let started = null;
  const after = await ws({ send: [set({ opGcodeFile: `printprt:${remotePath}` })], ms: 8000 });
  started = summary(after);
  return started;
}

try {
  switch (cmd) {
    case "status": {
      if (!opt.watch) { show({ ip: await printerIP(), ...summary(await ws({ ms: 3000 })) }); break; }
      for (;;) { console.log(new Date().toLocaleTimeString(), JSON.stringify(summary(await ws({ ms: 2500 })))); await new Promise((r) => setTimeout(r, 30000)); }
    }
    case "files": {
      const st = await ws({ send: [get({ reqGcodeFile: 1 })], ms: 4000 });
      const list = st.retGcodeFileInfo?.fileInfo ?? st.retGcodeFileInfo ?? st.fileInfo;
      show(list ?? { note: "no file list in reply", keys: Object.keys(st) });
      break;
    }
    case "upload": {
      const f = pos[0]; if (!f || !fs.existsSync(f)) throw new Error("usage: upload <file.gcode>");
      console.log("uploaded →", await upload(f));
      break;
    }
    case "start": {
      const n = pos[0]; if (!n) throw new Error("usage: start <name> --yes");
      const remote = n.startsWith("/") ? n : `${GCODE_DIR}/${path.basename(n)}`;
      show({ started: remote, ...(await guardedStart(remote)) });
      break;
    }
    case "send": {
      const f = pos[0]; if (!f || !fs.existsSync(f)) throw new Error("usage: send <file.gcode> --yes");
      if (!opt.yes) throw new Error("refusing to start without --yes (the user must approve the print first)");
      const remote = await upload(f);
      console.log("uploaded →", remote);
      show({ started: remote, ...(await guardedStart(remote)) });
      break;
    }
    case "home-test": {
      let err = null;
      const st = await ws({ send: [set({ autohome: "X Y Z" })], ms: 30000, onMessage: (j) => { if (j.err && (j.err.errcode || j.err.key)) err = j.err; } });
      show({ result: err ? "FAILED" : "ok (no error within 30 s)", err, ...summary(st) });
      break;
    }
    case "clear-error": {
      await ws({ send: [set({ cleanErr: 1 }), set({ gcodeCmd: "BLTOUCH_DEBUG COMMAND=reset" })], ms: 3000 });
      show(summary(await ws({ ms: 2500 })));
      break;
    }
    case "history": show((await ws({ send: [get({ reqHistory: 1 })], ms: 4000 })).historyList ?? "no history in reply"); break;
    case "mesh": show((await ws({ send: [get({ reqProbedMatrix: 1 })], ms: 4000 })).probedMatrix ?? "no mesh in reply"); break;
    case "raw": show(await ws({ send: [pos[0]], ms: Number(opt.ms) || 4000 })); break;
    default:
      console.log(fs.readFileSync(new URL(import.meta.url), "utf8").split("\n").filter((l) => l.startsWith("//")).join("\n"));
      process.exit(cmd ? 1 : 0);
  }
} catch (e) {
  console.error("error:", e.message);
  process.exit(1);
}
