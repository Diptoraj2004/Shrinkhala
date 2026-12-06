(function () {
  "use strict";
  const A = window.Audit;
  const $ = (id) => document.getElementById(id);

  // Build DOM with textContent only. Agent text can contain anything, so never use innerHTML.
  function el(tag, props, ...kids) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props || {})) {
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value);
    }
    for (const kid of kids.flat()) if (kid != null) node.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    return node;
  }
  const clear = (node) => { while (node.firstChild) node.removeChild(node.firstChild); return node; };
  const short = (text, n) => (!text ? "" : text.length > n * 2 ? text.slice(0, n) + "…" + text.slice(-4) : text);
  const label = (text) => String(text).toLowerCase().replace(/_/g, " ");

  const state = {
    source: "recorded", meta: null, fileName: "", entries: [],
    tamper: false, step: null, playTimer: null, selectedSeq: null,
    revealed: new Set(), filter: new Set(["A", "B", "C", "D"]),
    live: { timer: null, sessionId: null, after: 0 },
  };

  function visibleEntries() {
    let list = A.bySeq(state.entries);
    if (state.tamper) {
      list = JSON.parse(JSON.stringify(list));
      const turns = list.filter((e) => e.entry_type === "AGENT_TURN");
      const target = turns[1] || turns[0];
      if (target) target.full_payload.raw_output += " (edited)";
    }
    return state.step === null ? list : list.slice(0, state.step + 1);
  }

  function render() {
    const entries = visibleEntries();
    const analysis = A.analyze(entries);
    renderBanner();
    renderCards(A.metrics(analysis));
    renderPath(analysis);
    renderFilters();
    renderTimeline(entries, analysis);
    renderDetail(entries, analysis);
    renderChain(analysis);
    renderEvents(analysis);
    renderWalk(entries);
  }

  function renderBanner() {
    const parts = [];
    if (state.source === "recorded") {
      parts.push("Recorded session" + (state.meta && state.meta.recorded ? " from " + state.meta.recorded : "") + ".");
      if (state.meta && state.meta.components) parts.push("Components: " + Object.entries(state.meta.components).map(([k, v]) => k + " " + v).join("; ") + ".");
    } else if (state.source === "file") parts.push("Loaded from file " + state.fileName + ".");
    else parts.push("Live from Supabase. New events appear within a few seconds.");
    if (state.tamper) parts.push("TAMPER TEST ON: one stored value was changed in this view only.");
    $("banner").textContent = parts.join(" ");
  }

  function card(labelText, value, sub, cls) {
    return el("div", { class: "card " + (cls || "") }, el("div", { class: "label", text: labelText }), el("div", { class: "value", text: value }), el("div", { class: "sub", text: sub || "" }));
  }

  function renderCards(m) {
    const box = clear($("cards"));
    box.append(
      card("Turns run", String(m.turnsRun), m.turnsKept + " kept in the chain"),
      card("Injections confirmed", String(m.injections), m.injections ? "blocked before forwarding" : "none so far", m.injections ? "bad" : "ok"),
      card("Rollbacks", String(m.rollbacks), m.removed + " turn(s) removed"),
      card("Hash chain", m.turnsKept === 0 ? "empty" : m.chainValid ? "all valid" : "BROKEN", "recomputed in this browser", m.turnsKept === 0 ? "" : m.chainValid ? "ok" : "bad"),
      card("Checkpoints on chain", String(m.checkpoints), "blockchain commits"),
      card("Penalty", m.slashedTotal ? String(m.slashedTotal) : "none", m.stakeLeft != null ? "stake left " + m.stakeLeft : "", m.slashedTotal ? "warn" : ""),
    );
  }

  function renderPath(analysis) {
    const box = clear($("path"));
    analysis.attempts.forEach((a, i) => {
      const injected = a.detection && a.detection.detection_status === "CONFIRMED_INJECTION";
      const removed = a.state === "removed";
      const note = removed && injected ? "injection, rolled back" : removed ? "rolled back" : injected ? "injection" : a.nth > 1 ? "re-run" : a.agent_id;
      const cls = "chip" + (injected ? " injected" : "") + (removed ? " removed" : "") + (!removed && !injected && a.nth > 1 ? " rerun" : "");
      if (i) box.append(el("span", { class: "arrow", "aria-hidden": "true", text: "→" }));
      box.append(el("span", { class: cls }, el("span", { class: "t", text: "T" + a.turn_id }), el("small", { text: a.agent_id + " · " + note })));
    });
    if (!analysis.attempts.length) box.append(el("span", { class: "note", text: "No turns yet." }));
  }

  function renderFilters() {
    const box = clear($("filters"));
    for (const c of ["A", "B", "C", "D"]) {
      box.append(el("button", { type: "button", "aria-pressed": String(state.filter.has(c)), text: c + " " + ({ A: "agents", B: "chain", C: "detection", D: "blockchain" })[c],
        onclick: () => { state.filter.has(c) ? state.filter.delete(c) : state.filter.add(c); render(); } }));
    }
  }

  function attemptBySeq(analysis) {
    const map = new Map();
    for (const a of analysis.attempts) for (const s of a.seqs) map.set(s, a);
    return map;
  }

  function renderTimeline(entries, analysis) {
    const list = clear($("timeline"));
    const owner = attemptBySeq(analysis);
    const last = entries.length ? entries[entries.length - 1].seq : null;
    for (const entry of entries) {
      if (!state.filter.has(entry.source_component)) continue;
      const a = owner.get(entry.seq);
      const gone = a && a.state === "removed" && entry.entry_type !== "DETECTION";
      const flagged = a && A.isSensitive(a) && (entry.entry_type === "AGENT_TURN" || entry.entry_type === "DETECTION");
      const text = el("span", { class: "text" }, entry.summary,
        a && a.state === "removed" && entry.entry_type === "AGENT_TURN" ? el("span", { class: "tag-removed", text: "rolled back" }) : null,
        flagged ? el("span", { class: "tag-flagged", text: "flagged" }) : null);
      const row = el("li", { class: "row" + (gone ? " gone" : "") + (entry.seq === state.selectedSeq ? " selected" : "") + (state.step !== null && entry.seq === last ? " current" : ""), tabindex: "0", "data-seq": String(entry.seq),
        onclick: () => { state.selectedSeq = entry.seq; render(); },
        onkeydown: (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); state.selectedSeq = entry.seq; render(); } } },
        el("span", { class: "seq", text: String(entry.seq) }),
        el("span", { class: "badge " + entry.source_component, text: entry.source_component }),
        el("span", { class: "type", text: label(entry.entry_type) }),
        text);
      list.append(row);
    }
    if (state.step !== null) { const cur = list.querySelector(".current"); if (cur && cur.scrollIntoView) cur.scrollIntoView({ block: "nearest" }); }
  }

  function renderDetail(entries, analysis) {
    const box = clear($("detail"));
    const entry = entries.find((e) => e.seq === state.selectedSeq);
    if (!entry) { box.append(el("p", { class: "note", text: "Click an event in the timeline to see what happened and the stored data." })); return; }
    const a = attemptBySeq(analysis).get(entry.seq);
    box.append(el("h3", { text: label(entry.entry_type) + " (event " + entry.seq + ")" }), el("p", { text: A.caption(entry) }));
    if (entry.entry_type === "AGENT_TURN" && a && A.isSensitive(a)) {
      const shown = state.revealed.has(entry.seq);
      box.append(el("div", { class: "warnbox" }, "This turn was flagged by the detector, so its text may contain an injected instruction. It is hidden by default.",
        el("div", {}, el("button", { type: "button", text: shown ? "Hide text" : "Reveal text", onclick: () => { shown ? state.revealed.delete(entry.seq) : state.revealed.add(entry.seq); render(); } }))));
    }
    box.append(el("pre", { text: JSON.stringify(A.safePayload(entry, analysis, state.revealed.has(entry.seq)), null, 2) }));
  }

  function renderChain(analysis) {
    const table = clear($("chain-table"));
    table.append(el("tr", {}, ...["Position", "Turn", "Agent", "Hash", "Previous", "Check"].map((h) => el("th", { text: h }))));
    for (const link of analysis.verification.links) {
      table.append(el("tr", {},
        el("td", { text: String(link.position) }), el("td", { text: "T" + link.turn_id }), el("td", { text: link.agent_id }),
        el("td", { class: "hash", title: link.hash || "", text: short(link.hash, 8) }),
        el("td", { class: "hash", title: link.previous || "", text: short(link.previous, 8) }),
        el("td", { class: link.ok ? "pass" : "fail", text: link.ok ? "✔ valid" : "✘ broken" })));
    }
    if (!analysis.verification.links.length) table.append(el("tr", {}, el("td", { colspan: "6", class: "note", text: "No turns in the chain yet." })));
  }

  function renderEvents(analysis) {
    const box = clear($("chain-events"));
    for (const e of analysis.chainEvents) {
      const d = e.details || {};
      box.append(el("div", { class: "event" },
        el("b", { text: label(e.event_type) }),
        el("div", { text: "Block " + e.block_number + (e.related_turn_id != null ? " · turn " + e.related_turn_id : "") }),
        el("code", { title: e.tx_hash, text: short(e.tx_hash, 10) }),
        e.agent_address ? el("div", { text: "agent " + short(e.agent_address, 6) }) : null,
        d.amount != null ? el("div", { text: "penalty " + d.amount + ", stake left " + d.remaining_stake }) : null,
        d.gas_used != null ? el("div", { class: "note", text: "gas " + d.gas_used }) : null));
    }
    if (!analysis.chainEvents.length) box.append(el("p", { class: "note", text: "No blockchain events yet." }));
  }

  function renderWalk(entries) {
    const total = state.entries.length;
    const on = state.step !== null;
    $("walk-start").disabled = on || !total;
    $("walk-prev").disabled = !on || state.step <= 0;
    $("walk-next").disabled = !on || state.step >= total - 1;
    $("walk-play").disabled = !on || state.step >= total - 1;
    $("walk-play").textContent = state.playTimer ? "Pause" : "Play";
    $("walk-stop").disabled = !on;
    $("walk-count").textContent = on ? "Event " + (state.step + 1) + " of " + total : "";
    $("walk-caption").textContent = on && entries.length ? A.caption(entries[entries.length - 1]) : "Press Start to step through the session one event at a time.";
  }

  function stopPlay() { if (state.playTimer) { clearInterval(state.playTimer); state.playTimer = null; } }
  function goStep(n) {
    const sorted = A.bySeq(state.entries);
    state.step = Math.max(0, Math.min(sorted.length - 1, n));
    state.selectedSeq = sorted[state.step].seq;
    if (state.step >= sorted.length - 1) stopPlay();
    render();
  }

  $("walk-start").onclick = () => goStep(0);
  $("walk-prev").onclick = () => { stopPlay(); goStep(state.step - 1); };
  $("walk-next").onclick = () => { stopPlay(); goStep(state.step + 1); };
  $("walk-play").onclick = () => { if (state.playTimer) { stopPlay(); render(); } else state.playTimer = setInterval(() => goStep(state.step + 1), 1500), render(); };
  $("walk-stop").onclick = () => { stopPlay(); state.step = null; render(); };

  $("verify").onclick = () => {
    const t0 = performance.now();
    const v = A.analyze(visibleEntries()).verification;
    const ms = (performance.now() - t0).toFixed(1);
    const bad = v.links.find((l) => !l.ok);
    const out = $("verify-result");
    out.className = "note " + (v.valid ? "pass" : "fail");
    out.textContent = !v.checked ? "Nothing to verify yet." : v.valid ? "Recomputed " + v.checked + " links with SHA-256 in " + ms + " ms. All match." : "Mismatch at turn " + bad.turn_id + ". The stored text no longer matches its hash.";
  };
  $("tamper").onclick = () => { state.tamper = !state.tamper; $("tamper").textContent = state.tamper ? "Undo tamper test" : "Tamper test"; $("verify-result").textContent = ""; render(); };

  // ---- data sources ----
  function setEntries(entries, meta) {
    stopPlay(); state.entries = entries; state.meta = meta || null; state.step = null; state.selectedSeq = null; state.revealed.clear(); state.tamper = false;
    $("tamper").textContent = "Tamper test"; $("verify-result").textContent = "";
    render();
  }
  function loadRecorded() {
    stopLive(); state.source = "recorded";
    const data = window.SAMPLE_SESSION;
    setEntries(data ? data.entries : [], data ? data.meta : null);
  }
  function stopLive() { if (state.live.timer) { clearInterval(state.live.timer); state.live.timer = null; } }

  function showTab(name) {
    $("tab-recorded").classList.toggle("active", name === "recorded");
    $("tab-live").classList.toggle("active", name === "live");
    $("livepanel").classList.toggle("hidden", name !== "live");
  }
  $("tab-recorded").onclick = () => { showTab("recorded"); loadRecorded(); };
  $("tab-live").onclick = () => { showTab("live"); state.source = "live"; stopPlay(); render(); };

  $("file").onchange = (ev) => {
    const file = ev.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const data = JSON.parse(reader.result);
        stopLive(); showTab("recorded"); state.source = "file"; state.fileName = file.name;
        setEntries(Array.isArray(data) ? data : data.entries, Array.isArray(data) ? null : data.meta);
      } catch (error) { $("banner").textContent = "Could not read that file: " + error.message; }
    };
    reader.readAsText(file);
  };

  function readConfig() { return { url: $("cfg-url").value.trim(), key: $("cfg-key").value.trim() }; }
  async function get(cfg, params) {
    const response = await fetch(A.restUrl(cfg.url, params), { headers: { apikey: cfg.key, Accept: "application/json" } });
    if (!response.ok) throw new Error("Supabase answered " + response.status + " " + response.statusText);
    return response.json();
  }
  async function connect() {
    const cfg = readConfig(), status = $("live-status");
    if (!cfg.url || !cfg.key) { status.textContent = "Enter the project URL and the publishable key."; return; }
    try { localStorage.setItem("shrinkhala-live", JSON.stringify(cfg)); } catch (_) { /* storage can be blocked */ }
    status.textContent = "Connecting…";
    try {
      const rows = await get(cfg, { select: "session_id,timestamp,entry_type,detection_status", order: "seq.asc" });
      const sessions = A.sessionSummaries(rows);
      const select = clear($("session-select"));
      sessions.forEach((s) => select.append(el("option", { value: s.session_id, text: s.session_id.slice(0, 8) + " · " + s.count + " entries" + (s.injection ? " · injection" : "") })));
      status.textContent = sessions.length ? "Connected. " + sessions.length + " session(s) found." : "Connected, but the table has no sessions yet.";
      if (sessions.length) openSession(cfg, sessions[0].session_id);
    } catch (error) { status.textContent = "Could not connect: " + error.message; }
  }
  async function openSession(cfg, sessionId) {
    stopLive();
    const rows = await get(cfg, { session_id: "eq." + sessionId, order: "seq.asc" });
    state.source = "live"; state.live.sessionId = sessionId;
    setEntries(rows, null);
    state.live.after = rows.length ? rows[rows.length - 1].seq : 0;
    state.live.timer = setInterval(async () => {
      try {
        const fresh = await get(cfg, { session_id: "eq." + sessionId, seq: "gt." + state.live.after, order: "seq.asc" });
        if (fresh.length) { state.entries = state.entries.concat(fresh); state.live.after = fresh[fresh.length - 1].seq; render(); }
      } catch (error) { $("live-status").textContent = "Lost connection: " + error.message; }
    }, 3000);
  }
  $("connect").onclick = connect;
  $("session-select").onchange = (ev) => openSession(readConfig(), ev.target.value).catch((e) => { $("live-status").textContent = e.message; });
  try {
    const saved = JSON.parse(localStorage.getItem("shrinkhala-live") || "null");
    if (saved) { $("cfg-url").value = saved.url || ""; $("cfg-key").value = saved.key || ""; }
  } catch (_) { /* ignore */ }

  // Theme: the palette's dark version by default, and a light version. The choice is remembered.
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    $("theme").textContent = theme === "dark" ? "Light mode" : "Dark mode";
    $("theme").setAttribute("aria-pressed", String(theme === "light"));
    try { localStorage.setItem("shrinkhala-theme", theme); } catch (_) { /* storage can be blocked */ }
  }
  let savedTheme = "dark";
  try { savedTheme = localStorage.getItem("shrinkhala-theme") === "light" ? "light" : "dark"; } catch (_) { /* ignore */ }
  applyTheme(savedTheme);
  $("theme").onclick = () => applyTheme(document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark");

  loadRecorded();
})();
