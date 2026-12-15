/* Sketchboard client: Excalidraw + disk persistence + live sync + PNG snapshots for Claude.
 *
 * Anti-flicker rules:
 *  - Excalidraw's props never change after mount (status lives in its own tiny store), so saving never re-renders it.
 *  - Switching boards swaps the scene in place (no page reload).
 *  - A browser never re-applies its own save (server tags broadcasts with `from`), remote changes are applied only
 *    when they are strictly newer, and never in the middle of a drag/resize/text edit.
 *  - Images are fetched only when missing.
 */
(() => {
  const { createElement: h, useEffect, useRef, useState, useCallback, useMemo, useSyncExternalStore } = React;
  const { Excalidraw, restoreElements, exportToBlob, getCommonBounds, convertToExcalidrawElements,
    viewportCoordsToSceneCoords, sceneCoordsToViewportCoords } = ExcalidrawLib;

  const params = new URLSearchParams(location.search);
  const cleanName = (b) => String(b || "").replace(/[^a-zA-Z0-9_-]/g, "");
  let BOARD = cleanName(params.get("board")) || "main";
  const CLIENT_ID = Math.random().toString(36).slice(2);
  const TOKEN = params.get("t"); // present when the board is opened from the phone
  const q = (extra = "", board = BOARD) => `board=${board}&clientId=${CLIENT_ID}${TOKEN ? `&t=${encodeURIComponent(TOKEN)}` : ""}${extra}`;
  const viewKey = (b) => `sketchboard:view:${b}`;
  const boardURL = (b) => `?board=${encodeURIComponent(b)}${TOKEN ? `&t=${encodeURIComponent(TOKEN)}` : ""}`;

  const sig = (els) => els.map((e) => `${e.id}:${e.version}`).join("|");

  // ---- tiny store for the status pill / board name (keeps Excalidraw out of React re-renders)
  function createStore(initial) {
    let state = initial; const subs = new Set();
    return {
      get: () => state,
      set: (patch) => {
        const next = { ...state, ...patch };
        if (Object.keys(next).every((k) => next[k] === state[k])) return;
        state = next; subs.forEach((f) => f());
      },
      subscribe: (f) => { subs.add(f); return () => subs.delete(f); },
    };
  }
  const store = createStore({ kind: "ok", text: "loading…", board: BOARD, measuring: false });
  const useStore = () => useSyncExternalStore(store.subscribe, store.get);
  // crosshair cursor while the measure tool is active
  store.subscribe(() => document.querySelector(".excalidraw")?.classList.toggle("sb-measuring", store.get().measuring));
  const setStatus = (kind, text) => store.set({ kind, text });

  /** Apply remote elements only when strictly newer (same version = same edit, nothing to do). */
  function mergeElements(local, remote) {
    const byId = new Map(local.map((e) => [e.id, e]));
    let changed = false;
    for (const r of remote) {
      const l = byId.get(r.id);
      if (!l || r.version > l.version) { byId.set(r.id, r); changed = true; }
    }
    if (!changed) return null;
    const ids = local.map((e) => e.id);
    const known = new Set(ids);
    for (const r of remote) if (!known.has(r.id)) ids.push(r.id);
    return ids.map((id) => byId.get(id));
  }

  function loadView(b) {
    try { return JSON.parse(localStorage.getItem(viewKey(b))) || null; } catch { return null; }
  }
  function saveView(b, appState) {
    try { localStorage.setItem(viewKey(b), JSON.stringify({ scrollX: appState.scrollX, scrollY: appState.scrollY, zoom: appState.zoom })); } catch {}
  }

  const isInteracting = (s) => !!(s.draggingElement || s.resizingElement || s.editingElement || s.selectionElement || s.isResizing || s.isRotating);

  // ---- 📏 measure tool: drag to draw |———— 55mm ————|
  // It is an arrow with "bar" heads and a label bound to its middle, so editing the label (55mm → 66666mm) never
  // changes the line, and tools/helpers/board_measure.mjs reads it as a labelled reference line.
  const DIM_TOOL = { type: "custom", customType: "dimension" };
  const DEFAULT_DIM_LABEL = "? mm";

  function startDimensionTool(a) {
    a.setActiveTool(DIM_TOOL);
    store.set({ measuring: true });
  }

  /** Wire the drag on the canvas; returns an unsubscribe. `onDone(arrowId)` runs after a dimension is created. */
  /** Arrow (+ bound label) with a fixed id; convertToExcalidrawElements ignores `id` for arrows, so re-id here. */
  function makeDimension(id, x, y, dx, dy, style, label, version) {
    const made = convertToExcalidrawElements([{ type: "arrow", x, y, width: Math.abs(dx), height: Math.abs(dy),
      points: [[0, 0], [dx, dy]], ...style, ...(label ? { label } : {}) }]);
    const arrow = made.find((e) => e.type === "arrow");
    const text = made.find((e) => e.type === "text");
    arrow.id = id; arrow.version = version;
    if (text) { text.id = id + "-label"; text.containerId = id; text.version = version; arrow.boundElements = [{ type: "text", id: text.id }]; }
    return text ? [arrow, text] : [arrow];
  }

  function installDimensionTool(a, onDone) {
    let draft = null; // { id, x, y }
    const toScene = (ev) => viewportCoordsToSceneCoords({ clientX: ev.clientX, clientY: ev.clientY }, a.getAppState());
    const endPoint = (ev, from = draft) => {
      const p = toScene(ev);
      let dx = p.x - from.x, dy = p.y - from.y;
      if (ev.shiftKey) { // snap to 15° steps
        const L = Math.hypot(dx, dy), ang = Math.round(Math.atan2(dy, dx) / (Math.PI / 12)) * (Math.PI / 12);
        dx = L * Math.cos(ang); dy = L * Math.sin(ang);
      }
      return [dx, dy];
    };
    const style = () => {
      const s = a.getAppState();
      return { strokeColor: s.currentItemStrokeColor || "#1e1e1e", strokeWidth: s.currentItemStrokeWidth || 1, roughness: 0,
        startArrowhead: "bar", endArrowhead: "bar", customData: { kind: "dimension" } };
    };
    const upsert = (el) => a.updateScene({ elements: [...a.getSceneElementsIncludingDeleted().filter((e) => e.id !== el.id), el] });
    const onMove = (ev) => {
      if (!draft) return;
      const [dx, dy] = endPoint(ev);
      upsert(makeDimension(draft.id, draft.x, draft.y, dx, dy, style(), null, ++draft.version)[0]);
    };
    const onUp = (ev) => {
      window.removeEventListener("pointermove", onMove, true);
      if (!draft) return;
      const d = draft; draft = null;
      const [dx, dy] = endPoint(ev, d);
      if (Math.hypot(dx, dy) < 8) { // a click, not a drag: drop the draft
        const els = a.getSceneElementsIncludingDeleted();
        if (els.some((e) => e.id === d.id)) a.updateScene({ elements: els.map((e) => (e.id === d.id ? { ...e, isDeleted: true, version: e.version + 1 } : e)) });
        return;
      }
      const fontSize = Math.max(14, Math.min(28, Math.round(16 / (a.getAppState().zoom?.value || 1))));
      const made = makeDimension(d.id, d.x, d.y, dx, dy, style(), { text: DEFAULT_DIM_LABEL, fontSize, strokeColor: style().strokeColor }, d.version + 1);
      const ids = new Set(made.map((e) => e.id));
      a.updateScene({
        elements: [...a.getSceneElementsIncludingDeleted().filter((e) => !ids.has(e.id)), ...made],
        appState: { selectedElementIds: { [d.id]: true } },
      });
      a.setActiveTool({ type: "selection" });
      store.set({ measuring: false });
      onDone(d.id);
    };
    // Excalidraw's own down/up hooks (it swallows the window pointerup); moves are read in the capture phase
    const unsubDown = a.onPointerDown((tool, pds, ev) => {
      if (tool.type !== "custom" || tool.customType !== "dimension" || (ev && ev.button !== 0)) return;
      draft = { id: "dim-" + Math.random().toString(36).slice(2, 12), x: pds.origin.x, y: pds.origin.y, version: 1 };
      window.addEventListener("pointermove", onMove, true);
    });
    const unsubUp = a.onPointerUp((_tool, _pds, ev) => { if (draft) setTimeout(() => onUp(ev), 0); });
    return () => { unsubDown(); unsubUp(); window.removeEventListener("pointermove", onMove, true); };
  }

  /** Open the label editor of a dimension and select its text, so the user can just type "55mm". */
  function editDimensionLabel(a, arrowId) {
    const arrow = a.getSceneElements().find((e) => e.id === arrowId); if (!arrow) return;
    const [x0, y0] = arrow.points[0], [x1, y1] = arrow.points[arrow.points.length - 1];
    const mid = sceneCoordsToViewportCoords({ sceneX: arrow.x + (x0 + x1) / 2, sceneY: arrow.y + (y0 + y1) / 2 }, a.getAppState());
    const canvas = document.querySelector(".excalidraw__canvas.interactive") || document.querySelector(".excalidraw canvas:last-of-type");
    if (!canvas) return;
    canvas.dispatchEvent(new MouseEvent("dblclick", { bubbles: true, cancelable: true, clientX: mid.x, clientY: mid.y }));
    setTimeout(() => { const ta = document.querySelector(".excalidraw-wysiwyg"); if (ta) { ta.focus(); ta.select(); } }, 50);
  }

  // ---- "send from phone" dialog: QR code with the LAN link (token included)
  function PhoneDialog({ onClose }) {
    const { board } = useStore();
    const [info, setInfo] = useState(null);
    useEffect(() => { fetch(`/api/phone-link?${q()}`).then((r) => r.json()).then(setInfo).catch((e) => setInfo({ error: String(e) })); }, [board]);
    const body = !info ? "loading…"
      : info.error ? info.error
      : info.localOnly ? "The server was started with --local-only: restart it with `npm start` to allow the phone."
      : !info.url ? "This Mac has no Wi-Fi/LAN address right now."
      : h("div", null,
          h("div", { dangerouslySetInnerHTML: { __html: info.qr }, style: { width: 260, height: 260, margin: "0 auto", background: "#fff" } }),
          h("p", { style: { margin: "12px 0 4px" } }, "Scan with the phone camera (same Wi-Fi). Photos and 3D scans you send land on this board."),
          h("input", { readOnly: true, value: info.url, onFocus: (e) => e.target.select(), style: { width: "100%", boxSizing: "border-box", font: "12px ui-monospace, monospace", padding: 6 } }));
    return h("div", { className: "sb-modal", onClick: onClose },
      h("div", { className: "sb-dialog", onClick: (e) => e.stopPropagation() },
        h("div", { style: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 } },
          h("strong", null, `📱 Phone → board “${board}”`), h("button", { className: "sb-btn", onClick: onClose }, "✕")),
        body));
  }

  function BoardPicker({ onSwitch }) {
    const { board } = useStore();
    const [boards, setBoards] = useState([board]);
    useEffect(() => { fetch(`/api/boards?${q()}`).then((r) => r.json()).then(setBoards).catch(() => {}); }, [board]);
    const all = boards.includes(board) ? boards : [...boards, board];
    return h("select", {
      className: "sb-select", value: board, title: "Switch board",
      onChange: (e) => {
        if (e.target.value !== "__new") return onSwitch(e.target.value);
        const name = cleanName((prompt("New board name (letters, numbers, - and _):") || "").trim());
        if (name) onSwitch(name); else e.target.value = board;
      },
    }, ...[...all].sort().map((b) => h("option", { key: b, value: b }, b)), h("option", { value: "__new" }, "+ new board…"));
  }

  function StatusPill() {
    const { kind, text, board } = useStore();
    return h("div", { className: "sb-pill", title: `boards/${board}/` }, h("span", { className: `sb-dot ${kind}` }), text);
  }

  function MeasureButton({ onMeasure }) {
    const { measuring } = useStore();
    return h("button", { className: `sb-btn${measuring ? " active" : ""}`, title: "Measure line: drag to draw |— 55mm —|, then type the value (Shift = snap angle, Esc = cancel)", onClick: onMeasure }, "📏 Measure");
  }

  function TopRight({ onSwitch, onPhone, onMeasure }) {
    return h("div", { style: { display: "flex", gap: 6, alignItems: "center" } },
      h(MeasureButton, { onMeasure }),
      !TOKEN && h("button", { className: "sb-btn", title: "Send photos / 3D scans from your phone", onClick: onPhone }, "📱 Phone"),
      h(BoardPicker, { onSwitch }),
      h(StatusPill));
  }

  async function fetchScene(board, haveFiles) {
    // elements first without images, then only the images this tab lacks
    const scene = await fetch(`/api/scene?${q("&files=none", board)}`).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
    const missing = [...new Set((scene.elements || []).filter((e) => e.type === "image" && e.fileId && !haveFiles[e.fileId]).map((e) => e.fileId))];
    scene.files = missing.length
      ? (await fetch(`/api/scene?${q(`&files=${missing.map(encodeURIComponent).join(",")}`, board)}`).then((r) => r.json())).files || {}
      : {};
    return scene;
  }

  function App() {
    const [initialData, setInitialData] = useState(null);
    const [phoneOpen, setPhoneOpen] = useState(false);
    const [loadError, setLoadError] = useState(null);
    const api = useRef(null);
    const [apiReady, setApiReady] = useState(false);
    const lastSig = useRef("");
    const uploaded = useRef(new Set());
    const saveTimer = useRef(null);
    const snapTimer = useRef(null);
    const viewTimer = useRef(null);
    const switching = useRef(false);   // ignore onChange while a board swap is in progress
    const pull = useRef({ running: false, again: false });

    // ---- initial load from disk
    useEffect(() => {
      fetchScene(BOARD, {}).then((scene) => {
        const elements = restoreElements(scene.elements || [], null);
        uploaded.current = new Set(Object.keys(scene.files || {}));
        lastSig.current = sig(elements);
        const view = loadView(BOARD);
        setInitialData({
          elements,
          files: scene.files || {},
          appState: { ...(scene.appState || {}), ...(view || {}), collaborators: new Map() },
          scrollToContent: !view,
        });
        document.title = `Sketchboard · ${BOARD}`;
        setStatus("ok", "saved");
      }).catch((e) => { setLoadError("load failed: " + e.message); setStatus("error", "load failed"); });
    }, []);

    // ---- snapshot (PNG of whole board) so Claude can see it
    const snapshot = useCallback(async () => {
      const a = api.current; if (!a || switching.current) return;
      const board = BOARD;
      const elements = a.getSceneElements();
      if (!elements.length) return;
      const files = a.getFiles();
      const padding = 20;
      const blob = await exportToBlob({
        elements, files, mimeType: "image/png", exportPadding: padding, maxWidthOrHeight: 2400,
        appState: { exportBackground: true, viewBackgroundColor: a.getAppState().viewBackgroundColor || "#ffffff", exportWithDarkMode: false },
      });
      if (board !== BOARD) return; // board switched while exporting
      const [minX, minY, maxX, maxY] = getCommonBounds(elements);
      const bmp = await createImageBitmap(blob);
      const meta = { minX, minY, maxX, maxY, padding, pngWidth: bmp.width, pngHeight: bmp.height,
        scale: bmp.width / (maxX - minX + 2 * padding),
        note: "sceneX = minX - padding + pixelX/scale ; sceneY = minY - padding + pixelY/scale" };
      await fetch(`/api/snapshot?${q("&meta=" + encodeURIComponent(JSON.stringify(meta)), board)}`, { method: "POST", body: blob });
    }, []);
    const scheduleSnapshot = useCallback(() => { clearTimeout(snapTimer.current); snapTimer.current = setTimeout(snapshot, 1200); }, [snapshot]);

    // ---- save to disk
    const save = useCallback(async () => {
      const a = api.current; if (!a || switching.current) return;
      const board = BOARD;
      const elements = a.getSceneElementsIncludingDeleted();
      const s = sig(elements);
      const allFiles = a.getFiles();
      const newFiles = {};
      for (const [id, f] of Object.entries(allFiles)) if (!uploaded.current.has(id)) newFiles[id] = { id, mimeType: f.mimeType, dataURL: f.dataURL };
      if (s === lastSig.current && !Object.keys(newFiles).length) return;
      const slow = setTimeout(() => setStatus("saving", "saving…"), 600); // only show "saving…" when it is slow
      try {
        const r = await fetch(`/api/scene?${q("", board)}`, {
          method: "PUT", headers: { "content-type": "application/json" }, keepalive: true,
          body: JSON.stringify({ clientId: CLIENT_ID, elements, files: newFiles, appState: { viewBackgroundColor: a.getAppState().viewBackgroundColor } }),
        });
        if (!r.ok) throw new Error(r.status);
        if (board !== BOARD) return;
        lastSig.current = s;
        Object.keys(newFiles).forEach((id) => uploaded.current.add(id));
        setStatus("ok", "saved");
        scheduleSnapshot();
      } catch (e) {
        setStatus("error", "save failed — retrying");
        clearTimeout(saveTimer.current); saveTimer.current = setTimeout(save, 2000);
      } finally { clearTimeout(slow); }
    }, [scheduleSnapshot]);

    const onChange = useCallback((elements, appState) => {
      const t = appState.activeTool;
      store.set({ measuring: t.type === "custom" && t.customType === "dimension" });
      if (switching.current) return;
      const board = BOARD;
      clearTimeout(viewTimer.current); viewTimer.current = setTimeout(() => saveView(board, appState), 300);
      clearTimeout(saveTimer.current); saveTimer.current = setTimeout(save, 400);
    }, [save]);

    // ---- pull remote changes (Claude / phone / other tabs); coalesced, deferred while the user is mid-gesture
    const pullRemote = useCallback(async () => {
      const p = pull.current;
      if (p.running) { p.again = true; return; }
      const a = api.current; if (!a || switching.current) return;
      if (isInteracting(a.getAppState())) { setTimeout(pullRemote, 250); return; }
      p.running = true;
      const board = BOARD;
      try {
        const scene = await fetchScene(board, a.getFiles());
        if (board !== BOARD || switching.current) return;
        const newFiles = Object.values(scene.files || {});
        if (newFiles.length) { a.addFiles(newFiles); newFiles.forEach((f) => uploaded.current.add(f.id)); }
        const merged = mergeElements(a.getSceneElementsIncludingDeleted(), restoreElements(scene.elements || [], null));
        if (merged) {
          a.updateScene({ elements: merged });
          setStatus("claude", "updated from disk");
          scheduleSnapshot();
        }
      } catch {} finally {
        p.running = false;
        if (p.again) { p.again = false; pullRemote(); }
      }
    }, [scheduleSnapshot]);

    // ---- live updates channel, reopened when the board changes
    const { board } = useStore();
    useEffect(() => {
      if (!initialData) return;
      const es = new EventSource(`/api/events?${q("", board)}`);
      es.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);
        if (msg.type !== "scene-changed" || msg.from === CLIENT_ID) return;
        pullRemote();
      };
      es.onerror = () => { if (store.get().kind !== "error") setStatus("error", "server offline?"); };
      es.onopen = () => { if (store.get().kind === "error") setStatus("ok", "connected"); };
      return () => es.close();
    }, [initialData, board, pullRemote]);

    // ---- switch board in place (no page reload → no white flash)
    const switchBoard = useCallback(async (next, { push = true } = {}) => {
      next = cleanName(next);
      const a = api.current;
      if (!next || next === BOARD || !a) return;
      clearTimeout(saveTimer.current); await save();              // flush pending edits to the old board
      clearTimeout(snapTimer.current); clearTimeout(viewTimer.current);
      saveView(BOARD, a.getAppState());
      setStatus("ok", "loading…");
      let scene;
      try { scene = await fetchScene(next, a.getFiles()); }
      catch (e) { setStatus("error", "load failed: " + e.message); return; }
      switching.current = true;
      BOARD = next;
      if (push) history.pushState(null, "", boardURL(next));
      document.title = `Sketchboard · ${next}`;
      const elements = restoreElements(scene.elements || [], null);
      const files = Object.values(scene.files || {});
      if (files.length) a.addFiles(files);
      uploaded.current = new Set(Object.keys(a.getFiles())); // files known to this tab are on disk somewhere already
      lastSig.current = sig(elements);
      const view = loadView(next);
      a.updateScene({
        elements,
        appState: { viewBackgroundColor: scene.appState?.viewBackgroundColor || "#ffffff", selectedElementIds: {}, editingElement: null, ...(view || {}) },
      });
      a.history.clear();
      if (!view && elements.some((e) => !e.isDeleted)) a.scrollToContent(undefined, { fitToContent: true, animate: false });
      store.set({ board: next });
      setStatus("ok", "saved");
      // let Excalidraw's own onChange for the swap pass before re-enabling saves
      requestAnimationFrame(() => requestAnimationFrame(() => { switching.current = false; }));
    }, [save]);

    // browser back/forward between boards
    useEffect(() => {
      const f = () => switchBoard(cleanName(new URLSearchParams(location.search).get("board")) || "main", { push: false });
      window.addEventListener("popstate", f);
      return () => window.removeEventListener("popstate", f);
    }, [switchBoard]);

    // flush on tab close
    useEffect(() => {
      const f = () => save();
      window.addEventListener("beforeunload", f);
      return () => window.removeEventListener("beforeunload", f);
    }, [save]);

    // stable props → Excalidraw never re-renders because of our UI
    const openPhone = useCallback(() => setPhoneOpen(true), []);
    const toggleMeasure = useCallback(() => {
      const a = api.current; if (!a) return;
      if (store.get().measuring) { a.setActiveTool({ type: "selection" }); store.set({ measuring: false }); }
      else startDimensionTool(a);
    }, []);
    useEffect(() => {
      if (!apiReady || !api.current) return;
      const a = api.current;
      const off = installDimensionTool(a, (id) => setTimeout(() => editDimensionLabel(a, id), 30));
      const esc = (e) => { if (e.key === "Escape" && store.get().measuring) { a.setActiveTool({ type: "selection" }); store.set({ measuring: false }); } };
      window.addEventListener("keydown", esc);
      return () => { off(); window.removeEventListener("keydown", esc); };
    }, [apiReady]);
    const renderTopRightUI = useCallback(() => h(TopRight, { onSwitch: switchBoard, onPhone: openPhone, onMeasure: toggleMeasure }), [switchBoard, openPhone, toggleMeasure]);
    const UIOptions = useMemo(() => ({ canvasActions: { loadScene: false } }), []);
    const excalidrawAPI = useCallback((a) => { api.current = a; window.sketchboard = a; setApiReady(!!a); }, []);

    if (!initialData) return h("div", { className: "sb-loading" }, loadError || "");

    return h(React.Fragment, null, h(Excalidraw, {
      excalidrawAPI,
      initialData,
      onChange,
      UIOptions,
      renderTopRightUI,
    }), phoneOpen && h(PhoneDialog, { onClose: () => setPhoneOpen(false) }));
  }

  ReactDOM.createRoot(document.getElementById("root")).render(h(App));
})();
