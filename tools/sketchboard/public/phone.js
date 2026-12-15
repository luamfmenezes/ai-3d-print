/* Phone page: send photos / 3D scans to a board and watch the board (Claude's questions show up here). */
(() => {
  const params = new URLSearchParams(location.search);
  const T = params.get("t") || "";
  let BOARD = (params.get("board") || "main").replace(/[^a-zA-Z0-9_-]/g, "") || "main";
  const api = (p, extra = "") => `${p}?board=${encodeURIComponent(BOARD)}&t=${encodeURIComponent(T)}${extra}`;
  const $ = (id) => document.getElementById(id);

  // ---- board picker
  async function loadBoards() {
    const boards = await fetch(api("/api/boards")).then((r) => r.json()).catch(() => []);
    if (!boards.includes(BOARD)) boards.push(BOARD);
    $("board").innerHTML = boards.sort().map((b) => `<option ${b === BOARD ? "selected" : ""}>${b}</option>`).join("");
  }
  $("board").onchange = (e) => {
    BOARD = e.target.value;
    history.replaceState(null, "", `/phone?board=${BOARD}&t=${T}`);
    refreshAll();
    listen();
  };

  // ---- uploads (one request per file, raw body, with progress)
  function send(file) {
    const caption = $("caption").value.trim();
    $("queueCard").hidden = false;
    const row = document.createElement("div");
    row.className = "item";
    row.innerHTML = `<span class="name"></span><progress max="1" value="0"></progress><span class="st">…</span>`;
    row.querySelector(".name").textContent = file.name || "photo.jpg";
    $("queue").prepend(row);
    return new Promise((resolve) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", api("/api/upload", `&name=${encodeURIComponent(file.name || "photo.jpg")}&caption=${encodeURIComponent(caption)}`));
      xhr.upload.onprogress = (e) => { if (e.lengthComputable) row.querySelector("progress").value = e.loaded / e.total; };
      xhr.onload = () => {
        const st = row.querySelector(".st");
        if (xhr.status === 200) { st.textContent = "✓ on board"; st.className = "st ok"; row.querySelector("progress").remove(); }
        else { st.textContent = "failed"; st.className = "st err"; }
        resolve();
      };
      xhr.onerror = () => { row.querySelector(".st").textContent = "offline?"; row.querySelector(".st").className = "st err"; resolve(); };
      xhr.send(file);
    });
  }
  for (const id of ["cam", "lib", "any"]) {
    $(id).onchange = async (e) => {
      const files = [...e.target.files];
      e.target.value = "";
      for (const f of files) await send(f);
      refreshRecent();
    };
  }

  // ---- board picture + recent uploads
  function refreshSnap() {
    const img = $("snap");
    img.onload = () => { img.hidden = false; $("snapEmpty").hidden = true; };
    img.onerror = () => { img.hidden = true; $("snapEmpty").hidden = false; };
    img.src = api("/api/snapshot.png", `&v=${Date.now()}`);
    $("full").href = `/?board=${BOARD}&t=${T}`;
  }
  $("snap").onclick = () => window.open($("snap").src, "_blank");
  async function refreshRecent() {
    const list = await fetch(api("/api/uploads")).then((r) => r.json()).catch(() => []);
    $("recent").innerHTML = list.length
      ? list.slice(0, 30).map((f) => `<div>${f.name} · ${(f.bytes / 1e6).toFixed(1)} MB</div>`).join("")
      : "nothing yet";
  }
  const refreshAll = () => { refreshSnap(); refreshRecent(); };

  // ---- live: the Mac re-exports snapshot.png after every change
  let es;
  function listen() {
    if (es) es.close();
    es = new EventSource(api("/api/events", "&clientId=phone"));
    let t;
    es.onmessage = (ev) => {
      const m = JSON.parse(ev.data);
      if (m.type === "snapshot") { clearTimeout(t); t = setTimeout(refreshSnap, 300); }
    };
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refreshAll(); });

  loadBoards();
  refreshAll();
  listen();
})();
