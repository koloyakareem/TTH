const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

const state = {
  overview: null,
  actions: [],
  jobs: [],
  selectedJob: null,
  consoleOffset: 0,
  consoleDone: false,
  autoScroll: true,
  currentPath: "testing",
  skills: [],
  connected: false,
};

const TEXT_BINARY_EXT = new Set([
  "png", "jpg", "jpeg", "gif", "webp", "bmp", "ico", "pdf", "zip", "gz", "tar",
  "7z", "rar", "mp4", "mov", "mp3", "wav", "woff", "woff2", "ttf", "db", "sqlite",
]);

async function api(path, opts) {
  const res = await fetch(path, opts);
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch (_) {}
    throw new Error(detail);
  }
  const ct = res.headers.get("content-type") || "";
  return ct.includes("application/json") ? res.json() : res.text();
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function fmtSize(n) {
  if (!n) return "";
  if (n < 1024) return `${n}B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)}K`;
  return `${(n / 1024 / 1024).toFixed(1)}M`;
}

function fmtDur(sec) {
  sec = Math.max(0, Math.floor(sec || 0));
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return m ? `${m}m${String(s).padStart(2, "0")}s` : `${s}s`;
}

function toast(msg, isErr = false) {
  const el = $("#toast");
  el.textContent = msg;
  el.className = "toast" + (isErr ? " err" : "");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.add("hidden"), 3200);
}

/* ----------------------------- overview ----------------------------- */
async function refreshOverview() {
  try {
    const data = await api("/api/overview");
    state.overview = data;
    state.actions = data.actions;
    state.skills = data.skills || [];
    state.models = data.models || [];
    state.defaultModel = data.default_model || "";
    state.connected = true;
    setConn(true);
    $("#workspaceLabel").textContent = data.workspace || "workspace";
    renderModels();
    renderActions();
    renderTargets(data.target_tree || []);
    renderSkills(state.skills);
    renderFindingsSummary(data.totals || {});
  } catch (err) {
    setConn(false);
    toast(`overview failed: ${err.message}`, true);
  }
}

function setConn(ok) {
  const dot = $("#connDot");
  dot.className = "dot " + (ok ? "online" : "offline");
  $("#connText").textContent = ok ? "connected" : "disconnected";
}

function renderActions() {
  const order = ["Discovery", "Attack", "Output", "System"];
  const groups = {};
  for (const a of state.actions) (groups[a.group] ||= []).push(a);
  const wrap = $("#actionGroups");
  wrap.innerHTML = "";
  for (const g of order) {
    if (!groups[g]) continue;
    const box = document.createElement("div");
    box.className = "action-group";
    box.innerHTML = `<div class="group-label">${escapeHtml(g)}</div>`;
    const tiles = document.createElement("div");
    tiles.className = "tiles";
    for (const a of groups[g]) {
      const btn = document.createElement("button");
      btn.className = `tile tone-${a.tone}`;
      btn.dataset.action = a.id;
      btn.innerHTML = `
        <span class="t-name">${escapeHtml(a.label)}</span>
        <span class="t-blurb">${escapeHtml(a.blurb)}</span>
        <span class="t-run">RUN</span>`;
      btn.addEventListener("click", () => startJob(a.id));
      tiles.appendChild(btn);
    }
    box.appendChild(tiles);
    wrap.appendChild(box);
  }
}

function renderModels() {
  const sel = $("#modelSelect");
  if (!sel || !state.models.length) return;
  const current = sel.value || state.defaultModel;
  sel.innerHTML = "";
  for (const m of state.models) {
    const opt = document.createElement("option");
    opt.value = m;
    opt.textContent = m;
    sel.appendChild(opt);
  }
  if (current && state.models.includes(current)) sel.value = current;
}

function renderFindingsSummary(totals) {
  const hint = $("#jobsHint");
  if (hint) hint.textContent = "click a job to stream its output";
}

function renderTargets(tree) {
  const list = $("#targetList");
  list.innerHTML = "";
  const crumb = $("#crumb");
  crumb.innerHTML = `<a href="#" data-path="testing">testing</a>`;

  if (!tree.length) {
    list.innerHTML = `<div class="item"><span class="i-name muted">no targets under testing/</span></div>`;
    return;
  }
  for (const root of tree) {
    const rootItem = document.createElement("div");
    rootItem.className = "item";
    rootItem.innerHTML = `<span class="i-icon dir">[]</span>
      <span class="i-name">${escapeHtml(root.name)}</span>
      <span class="i-meta">${root.children.length} target(s)</span>`;
    rootItem.addEventListener("click", () => openDir(root.path));
    list.appendChild(rootItem);
    for (const child of root.children) {
      const c = child.counts || {};
      const bits = [];
      if (c.notes) bits.push(`${c.notes} notes`);
      if (c.reports) bits.push(`${c.reports} reports`);
      if (c.evidence) bits.push(`${c.evidence} evidence`);
      const item = document.createElement("div");
      item.className = "item";
      item.style.paddingLeft = "26px";
      item.innerHTML = `<span class="i-icon dir">-</span>
        <span class="i-name">${escapeHtml(child.name)}</span>
        <span class="i-meta">${escapeHtml(bits.join(" / ") || "empty")}</span>`;
      item.addEventListener("click", () => openDir(child.path));
      list.appendChild(item);
    }
  }
}

/* ------------------------------ browser ------------------------------ */
async function openDir(path) {
  try {
    const data = await api(`/api/list?path=${encodeURIComponent(path)}`);
    state.currentPath = data.path;
    renderCrumb(data.path);
    const list = $("#targetList");
    list.innerHTML = "";
    if (!data.entries.length) {
      list.innerHTML = `<div class="item"><span class="i-name muted">empty directory</span></div>`;
      return;
    }
    for (const e of data.entries) {
      const item = document.createElement("div");
      item.className = "item";
      item.innerHTML = `
        <span class="i-icon ${e.type === "dir" ? "dir" : ""}">${e.type === "dir" ? "[]" : "-"}</span>
        <span class="i-name">${escapeHtml(e.name)}</span>
        <span class="i-meta">${e.type === "dir" ? "dir" : fmtSize(e.size)}</span>`;
      item.addEventListener("click", () => {
        if (e.type === "dir") openDir(e.path);
        else previewFile(e.path, e.name);
      });
      list.appendChild(item);
    }
  } catch (err) {
    toast(`list failed: ${err.message}`, true);
  }
}

function renderCrumb(path) {
  const crumb = $("#crumb");
  crumb.innerHTML = "";
  const parts = path.split("/");
  let acc = "";
  parts.forEach((part, i) => {
    acc = acc ? `${acc}/${part}` : part;
    const a = document.createElement("a");
    a.href = "#";
    a.textContent = part;
    a.addEventListener("click", (ev) => { ev.preventDefault(); openDir(acc); });
    crumb.appendChild(a);
    if (i < parts.length - 1) {
      const sp = document.createElement("span");
      sp.textContent = " / ";
      crumb.appendChild(sp);
    }
  });
}

/* ------------------------------ findings ----------------------------- */
async function refreshFindings() {
  try {
    const data = await api("/api/findings");
    const list = $("#findingsList");
    list.innerHTML = "";
    if (!data.findings.length) {
      list.innerHTML = `<div class="item"><span class="i-name muted">no reports/evidence yet</span></div>`;
      return;
    }
    for (const f of data.findings) {
      const chip = document.createElement("div");
      chip.className = "file-chip";
      chip.innerHTML = `
        <span class="fc-kind ${f.kind === "evidence" ? "evidence" : ""}">${escapeHtml(f.kind)}</span>
        <span class="fc-name">${escapeHtml(f.name)}</span>
        <span class="fc-target">${escapeHtml(f.target)}</span>`;
      chip.addEventListener("click", () => previewFile(f.path, f.name));
      list.appendChild(chip);
    }
  } catch (err) {
    toast(`findings failed: ${err.message}`, true);
  }
}

/* ------------------------------- skills ------------------------------ */
function renderSkills(skills) {
  const list = $("#skillList");
  list.innerHTML = "";
  for (const s of skills) {
    const item = document.createElement("div");
    item.className = "item";
    const sevClass = ["critical", "high"].includes(s.severity) ? "ln-err" : "muted";
    item.innerHTML = `
      <span class="i-icon dir">#</span>
      <span class="i-name">${escapeHtml(s.name)}</span>
      <span class="i-meta ${sevClass}">${escapeHtml(s.severity || s.phase)}</span>`;
    item.addEventListener("click", () => previewSkill(s));
    list.appendChild(item);
  }
}

async function previewSkill(s) {
  try {
    const text = await api(`/api/skill?name=${encodeURIComponent(s.id)}`);
    openModal(`skill: ${s.name}`, text);
  } catch (err) {
    toast(`skill failed: ${err.message}`, true);
  }
}

/* ------------------------------- memory ------------------------------ */
async function refreshMemory() {
  try {
    const data = await api("/api/memory");
    $("#ledger").textContent = data.ledger_tail || "(empty)";
    $("#fpCount").textContent = data.fp_count || 0;
    const list = $("#fpList");
    list.innerHTML = "";
    for (const line of (data.fp_entries || []).slice(-20)) {
      const item = document.createElement("div");
      item.className = "item";
      item.innerHTML = `<span class="i-name">${escapeHtml(line)}</span>`;
      list.appendChild(item);
    }
  } catch (err) {
    toast(`memory failed: ${err.message}`, true);
  }
}

/* -------------------------------- jobs ------------------------------- */
async function refreshJobs() {
  try {
    const data = await api("/api/jobs");
    state.jobs = data.jobs;
    renderJobs();
    const running = state.jobs.filter((j) => j.status === "running").length;
    $("#jobsRunning").textContent = `${running} running`;
    if (state.selectedJob) {
      const job = state.jobs.find((j) => j.id === state.selectedJob);
      $("#stopBtn").disabled = !job || job.status !== "running";
      if (job) $("#consoleTitle").textContent = `${job.action} / ${job.target || "workspace"}`;
    }
  } catch (err) {
    setConn(false);
  }
}

function renderJobs() {
  const list = $("#jobList");
  list.innerHTML = "";
  if (!state.jobs.length) {
    $("#jobsHint").textContent = "none yet";
    list.innerHTML = `<div class="item"><span class="i-name muted">launch an action to create a job</span></div>`;
    return;
  }
  $("#jobsHint").textContent = `${state.jobs.length} total`;
  for (const j of state.jobs) {
    const row = document.createElement("div");
    row.className = "job" + (j.id === state.selectedJob ? " selected" : "");
    if (j.model) row.title = `model: ${j.model}`;
    row.innerHTML = `
      <span class="j-status ${j.status}"></span>
      <span class="j-action">${escapeHtml(j.action)}</span>
      <span class="j-target">${escapeHtml(j.target || "(workspace)")}</span>
      <span class="j-meta">${j.status === "running" ? fmtDur(j.duration) : j.status}</span>`;
    row.addEventListener("click", () => selectJob(j.id));
    const x = document.createElement("button");
    x.className = "j-x";
    x.textContent = "\u00d7";
    x.title = "remove job (stops if running)";
    x.addEventListener("click", async (ev) => {
      ev.stopPropagation();
      try {
        await api(`/api/jobs/${j.id}`, { method: "DELETE" });
        if (state.selectedJob === j.id) resetConsole("job removed");
        refreshJobs();
      } catch (err) { toast(err.message, true); }
    });
    row.appendChild(x);
    list.appendChild(row);
  }
}

async function startJob(actionId) {
  const action = state.actions.find((a) => a.id === actionId);
  if (!action) return;
  const target = $("#targetInput").value.trim();
  if (action.target_required && !target) {
    toast(`${action.label} needs a target — fill the scope box`, true);
    $("#targetInput").focus();
    return;
  }
  try {
    const job = await api("/api/jobs", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        action: actionId,
        target,
        auto: $("#autoToggle").checked,
        model: $("#modelSelect").value,
      }),
    });
    selectJob(job.id);
    refreshJobs();
  } catch (err) {
    toast(`cannot start: ${err.message}`, true);
  }
}

function resetConsole(msg) {
  $("#console").textContent = "";
  if (msg) {
    const span = document.createElement("span");
    span.className = "muted";
    span.textContent = msg;
    $("#console").appendChild(span);
  }
}

function selectJob(id) {
  state.selectedJob = id;
  state.consoleOffset = 0;
  state.consoleDone = false;
  resetConsole("");
  refreshJobs();
  pollConsole();
}

function appendConsole(text) {
  const pre = $("#console");
  if (pre.querySelector(".muted") && pre.textContent.trim()) {
    pre.textContent = "";
  }
  const frag = document.createDocumentFragment();
  for (const line of text.split("\n")) {
    if (line === "" && text.length === 0) continue;
    const span = document.createElement("span");
    if (line.startsWith("$ ")) span.className = "ln-cmd";
    else if (/error|failed|exception|traceback|denied/i.test(line)) span.className = "ln-err";
    span.textContent = line + "\n";
    frag.appendChild(span);
  }
  pre.appendChild(frag);
  if (state.autoScroll) pre.scrollTop = pre.scrollHeight;
}

async function pollConsole() {
  if (!state.selectedJob) return;
  const id = state.selectedJob;
  try {
    const data = await api(`/api/jobs/${id}?offset=${state.consoleOffset}`);
    if (id !== state.selectedJob) return;
    state.consoleOffset = data.offset;
    if (data.log) appendConsole(data.log);
    const job = state.jobs.find((j) => j.id === id);
    $("#stopBtn").disabled = !job || job.status !== "running";
    const finished =
      data.status !== "running" &&
      (data.status !== "stopped" || data.returncode !== null);
    if (finished) state.consoleDone = true;
  } catch (err) {
    /* job may have been deleted */
  }
}

/* -------------------------------- modal ------------------------------ */
function openModal(title, text) {
  $("#modalTitle").textContent = title;
  $("#modalBody").textContent = text;
  $("#modalBody").style.whiteSpace = "pre-wrap";
  $("#modalRaw").href = "#";
  $("#modal").classList.remove("hidden");
}

function openModalHtml(title, rawUrl, html) {
  $("#modalTitle").textContent = title;
  $("#modalBody").innerHTML = html;
  $("#modalBody").style.whiteSpace = "normal";
  $("#modalRaw").href = rawUrl;
  $("#modal").classList.remove("hidden");
}

async function previewFile(path, name) {
  const ext = (name.split(".").pop() || "").toLowerCase();
  const rawUrl = `/api/raw?path=${encodeURIComponent(path)}`;
  if (TEXT_BINARY_EXT.has(ext)) {
    if (["png", "jpg", "jpeg", "gif", "webp", "bmp", "svg", "ico"].includes(ext)) {
      openModalHtml(name, rawUrl, `<img src="${rawUrl}" alt="${escapeHtml(name)}" style="max-width:100%;border-radius:8px" />`);
    } else {
      openModalHtml(name, rawUrl, `<iframe src="${rawUrl}" style="width:100%;height:70vh;border:0;border-radius:8px;background:#fff"></iframe>`);
    }
    return;
  }
  try {
    const text = await api(`/api/file?path=${encodeURIComponent(path)}`);
    openModal(name, text);
  } catch (err) {
    toast(`preview failed: ${err.message}`, true);
  }
}

/* ------------------------------- wiring ------------------------------ */
function bindTabs() {
  $$(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      $$(".tab").forEach((t) => t.classList.remove("active"));
      $$(".tab-panel").forEach((p) => p.classList.remove("active"));
      tab.classList.add("active");
      $(`#panel-${tab.dataset.tab}`).classList.add("active");
      if (tab.dataset.tab === "findings") refreshFindings();
      if (tab.dataset.tab === "memory") refreshMemory();
    });
  });
}

function bindControls() {
  $("#huntBtn").addEventListener("click", () => {
    const target = $("#targetInput").value.trim();
    if (!target) { toast("Target required!", true); return; }
    startJob("TapToHunt");
  });

  $("#targetInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      const target = $("#targetInput").value.trim();
      if (!target) { toast("Target required!", true); return; }
      startJob("TapToHunt");
    }
  });

  $("#stopBtn").addEventListener("click", async () => {
    if (!state.selectedJob) return;
    try {
      await api(`/api/jobs/${state.selectedJob}/stop`, { method: "POST" });
      toast("stop requested");
      refreshJobs();
    } catch (err) { toast(err.message, true); }
  });
  
  $("#clearBtn").addEventListener("click", () => resetConsole("view cleared"));
  $("#autoScrollBtn").addEventListener("click", () => {
    state.autoScroll = !state.autoScroll;
    $("#autoScrollBtn").textContent = `autoscroll: ${state.autoScroll ? "on" : "off"}`;
    $("#autoScrollBtn").dataset.on = state.autoScroll ? "1" : "0";
  });
  
  $("#modalClose").addEventListener("click", () => $("#modal").classList.add("hidden"));
  $("#modal").addEventListener("click", (e) => {
    if (e.target.id === "modal") $("#modal").classList.add("hidden");
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") $("#modal").classList.add("hidden");
  });
}

async function boot() {
  bindTabs();
  bindControls();
  await refreshOverview();
  await refreshJobs();
  setInterval(refreshJobs, 1500);
  setInterval(() => {
    if (state.selectedJob && !state.consoleDone) pollConsole();
  }, 900);
  setInterval(refreshOverview, 30000);
}

boot();
