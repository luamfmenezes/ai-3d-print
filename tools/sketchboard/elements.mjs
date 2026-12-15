// Minimal Excalidraw element factory shared by the server (phone uploads) and helpers.
import crypto from "node:crypto";

const rnd = () => crypto.randomInt(1, 2 ** 31 - 1);
const newId = () => crypto.randomBytes(10).toString("base64url");

function base(type, x, y, w, h, extra = {}) {
  return {
    id: newId(), type, x, y, width: w, height: h, angle: 0,
    strokeColor: "#1e1e1e", backgroundColor: "transparent", fillStyle: "solid",
    strokeWidth: 2, strokeStyle: "solid", roughness: 1, opacity: 100,
    groupIds: [], frameId: null, roundness: null, seed: rnd(), version: 1, versionNonce: rnd(), isDeleted: false,
    boundElements: null, updated: Date.now(), link: null, locked: false, customData: {}, ...extra,
  };
}

export function makeImage(fileId, x, y, w, h, extra = {}) {
  return base("image", x, y, w, h, { fileId, status: "saved", scale: [1, 1], crop: null, ...extra });
}

export function makeText(text, x, y, size = 20, color = "#1e1e1e") {
  const lines = String(text).split("\n");
  const w = Math.max(...lines.map((l) => l.length)) * size * 0.55, h = lines.length * size * 1.25;
  return base("text", x, y, w, h, {
    strokeColor: color, text, originalText: text, fontSize: size, fontFamily: 1,
    textAlign: "left", verticalAlign: "top", containerId: null, lineHeight: 1.25, autoResize: true,
  });
}

/** [minX, minY, maxX, maxY] of elements in scene coordinates. */
export function boundsOf(els) {
  let a = Infinity, b = Infinity, c = -Infinity, d = -Infinity;
  for (const e of els) {
    if (e.points) for (const [px, py] of e.points) { a = Math.min(a, e.x + px); b = Math.min(b, e.y + py); c = Math.max(c, e.x + px); d = Math.max(d, e.y + py); }
    else { a = Math.min(a, e.x); b = Math.min(b, e.y); c = Math.max(c, e.x + e.width); d = Math.max(d, e.y + e.height); }
  }
  return els.length ? [a, b, c, d] : [0, 0, 0, 0];
}
