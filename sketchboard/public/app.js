/* Sketchboard client: Excalidraw + disk persistence + live sync + PNG snapshots for Claude. */
(() => {
  const { createElement: h, useEffect, useRef, useState, useCallback } = React;
  const { Excalidraw, restoreElements, exportToBlob, getCommonBounds } = ExcalidrawLib;

  const params = new URLSearchParams(location.search);
  const BOARD = (params.get("board") || "main").replace(/[^a-zA-Z0-9_-]/g, "") || "main";
  const CLIENT_ID = Math.random().toString(36).slice(2);
  const q = (extra = "") => `board=${BOARD}&clientId=${CLIENT_ID}${extra}`;
  const VIEW_KEY = `sketchboard:view:${BOARD}`;
  document.title = `Sketchboard · ${BOARD}`;

  const sig = (els) => els.map((e) => `${e.id}:${e.version}`).join("|");

  function mergeElements(local, remote) {
    const byId = new Map(local.map((e) => [e.id, e]));
    let changed = false;
    for (const r of remote) {
      const l = byId.get(r.id);
      if (!l || r.version > l.version || (r.version === l.version && r.versionNonce < l.versionNonce && r.versionNonce !== l.versionNonce)) {
        byId.set(r.id, r); changed = true;
      }
    }
    if (!changed) return null;
    const ids = local.map((e) => e.id);
    for (const r of remote) if (!ids.includes(r.id)) ids.push(r.id);
    return ids.map((id) => byId.get(id));
  }

  function loadView() {
    try { return JSON.parse(localStorage.getItem(VIEW_KEY)) || {}; } catch { return {}; }
  }
  function saveView(appState) {
    try { localStorage.setItem(VIEW_KEY, JSON.stringify({ scrollX: appState.scrollX, scrollY: appState.scrollY, zoom: appState.zoom })); } catch {}
  }

  function App() {
    const [initialData, setInitialData] = useState(null);
    const [status, setStatus] = useState({ kind: "ok", text: "loading…" });
    const api = useRef(null);
    const lastSig = useRef("");
    const uploaded = useRef(new Set());
    const saveTimer = useRef(null);
    const snapTimer = useRef(null);
    const viewTimer = useRef(null);

    // ---- initial load from disk
    useEffect(() => {
      fetch(`/api/scene?${q()}`).then((r) => r.json()).then((scene) => {
        const elements = restoreElements(scene.elements || [], null);
        Object.keys(scene.files || {}).forEach((id) => uploaded.current.add(id));
        lastSig.current = sig(elements);
        setInitialData({
          elements,
          files: scene.files || {},
          appState: { ...(scene.appState || {}), ...loadView(), collaborators: new Map() },
          scrollToContent: !localStorage.getItem(VIEW_KEY),
        });
        setStatus({ kind: "ok", text: "saved" });
      }).catch((e) => setStatus({ kind: "error", text: "load failed: " + e.message }));
    }, []);

    // ---- snapshot (PNG of whole board) so Claude can see it
    const snapshot = useCallback(async () => {
      const a = api.current; if (!a) return;
      const elements = a.getSceneElements();
      if (!elements.length) return;
      const files = a.getFiles();
      const padding = 20;
      const blob = await exportToBlob({
        elements, files, mimeType: "image/png", exportPadding: padding, maxWidthOrHeight: 2400,
        appState: { exportBackground: true, viewBackgroundColor: a.getAppState().viewBackgroundColor || "#ffffff", exportWithDarkMode: false },
      });
      const [minX, minY, maxX, maxY] = getCommonBounds(elements);
      const bmp = await createImageBitmap(blob);
      const meta = { minX, minY, maxX, maxY, padding, pngWidth: bmp.width, pngHeight: bmp.height,
        scale: bmp.width / (maxX - minX + 2 * padding),
        note: "sceneX = minX - padding + pixelX/scale ; sceneY = minY - padding + pixelY/scale" };
      await fetch(`/api/snapshot?${q("&meta=" + encodeURIComponent(JSON.stringify(meta)))}`, { method: "POST", body: blob });
    }, []);

    // ---- save to disk
    const save = useCallback(async () => {
      const a = api.current; if (!a) return;
      const elements = a.getSceneElementsIncludingDeleted();
      const s = sig(elements);
      const allFiles = a.getFiles();
      const newFiles = {};
      for (const [id, f] of Object.entries(allFiles)) if (!uploaded.current.has(id)) newFiles[id] = { id, mimeType: f.mimeType, dataURL: f.dataURL };
      if (s === lastSig.current && !Object.keys(newFiles).length) return;
      setStatus({ kind: "saving", text: "saving…" });
      try {
        const r = await fetch(`/api/scene?${q()}`, {
          method: "PUT", headers: { "content-type": "application/json" },
          body: JSON.stringify({ clientId: CLIENT_ID, elements, files: newFiles, appState: { viewBackgroundColor: a.getAppState().viewBackgroundColor } }),
        });
        if (!r.ok) throw new Error(r.status);
        lastSig.current = s;
        Object.keys(newFiles).forEach((id) => uploaded.current.add(id));
        setStatus({ kind: "ok", text: "saved" });
        clearTimeout(snapTimer.current); snapTimer.current = setTimeout(snapshot, 1200);
      } catch (e) {
        setStatus({ kind: "error", text: "save failed — retrying" });
        clearTimeout(saveTimer.current); saveTimer.current = setTimeout(save, 2000);
      }
    }, [snapshot]);

    const onChange = useCallback((elements, appState) => {
      clearTimeout(viewTimer.current); viewTimer.current = setTimeout(() => saveView(appState), 300);
      clearTimeout(saveTimer.current); saveTimer.current = setTimeout(save, 400);
    }, [save]);

    // ---- live updates from Claude / other tabs
    useEffect(() => {
      if (!initialData) return;
      const es = new EventSource(`/api/events?${q()}`);
      es.onmessage = async (ev) => {
        const msg = JSON.parse(ev.data);
        if (msg.type !== "scene-changed" || !api.current) return;
        const scene = await fetch(`/api/scene?${q()}`).then((r) => r.json());
        const a = api.current;
        const newFiles = Object.values(scene.files || {}).filter((f) => !a.getFiles()[f.id]);
        if (newFiles.length) { a.addFiles(newFiles); newFiles.forEach((f) => uploaded.current.add(f.id)); }
        const merged = mergeElements(a.getSceneElementsIncludingDeleted(), restoreElements(scene.elements || [], null));
        if (merged) {
          a.updateScene({ elements: merged });
          setStatus({ kind: "claude", text: "updated from disk" });
          clearTimeout(snapTimer.current); snapTimer.current = setTimeout(snapshot, 1200);
        }
      };
      es.onerror = () => setStatus((s) => (s.kind === "error" ? s : { kind: "error", text: "server offline?" }));
      es.onopen = () => setStatus((s) => (s.kind === "error" ? { kind: "ok", text: "connected" } : s));
      return () => es.close();
    }, [initialData, snapshot]);

    // flush on tab close
    useEffect(() => {
      const f = () => save();
      window.addEventListener("beforeunload", f);
      return () => window.removeEventListener("beforeunload", f);
    }, [save]);

    if (!initialData) return h("div", { style: { padding: 20, font: "14px system-ui" } }, status.text);

    return h(Excalidraw, {
      excalidrawAPI: (a) => { api.current = a; window.sketchboard = a; },
      initialData,
      onChange,
      name: BOARD,
      UIOptions: { canvasActions: { loadScene: false } },
      renderTopRightUI: () => h("div", { className: "sb-pill", title: `boards/${BOARD}/` },
        h("span", { className: `sb-dot ${status.kind}` }), `${BOARD} · ${status.text}`),
    });
  }

  ReactDOM.createRoot(document.getElementById("root")).render(h(App));
})();
