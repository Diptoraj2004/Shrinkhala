import { useEffect, useMemo, useState } from "react";

const Audit = window.Audit;
const fixture = window.SAMPLE_SESSION || null;

const COMPONENTS = [
  { id: "A", name: "Agent swarm", detail: "Execution & handoff" },
  { id: "B", name: "Gateway", detail: "Hash verification" },
  { id: "C", name: "Detector / healer", detail: "Containment decision" },
  { id: "D", name: "Blockchain", detail: "Checkpoint & enforcement" },
  { id: "E", name: "Audit trail", detail: "Append-only record" },
];

const ENTRY_LABELS = {
  AGENT_TURN: "Agent turn",
  HASH_VERIFIED: "Hash verified",
  DETECTION: "Detection",
  HEALING_DIRECTIVE: "Healing directive",
  CHAIN_TRUNCATION: "Chain rollback",
  CHAIN_EVENT: "Blockchain event",
};

function shortHash(value, size = 9) {
  if (!value) return "—";
  return value.length > size * 2 ? `${value.slice(0, size)}…${value.slice(-5)}` : value;
}

function formatTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function Icon({ name, size = 18 }) {
  const paths = {
    shield: <><path d="M12 3 20 6v5c0 5-3.4 8.1-8 10-4.6-1.9-8-5-8-10V6z" /><path d="m8.5 12 2.2 2.2 4.8-5" /></>,
    pulse: <><path d="M3 12h4l2-6 4 12 2-6h6" /></>,
    nodes: <><circle cx="12" cy="5" r="2.5" /><circle cx="5" cy="18" r="2.5" /><circle cx="19" cy="18" r="2.5" /><path d="m10.8 7.2-4.5 8.6m6.9-8.6 4.5 8.6M7.5 18h9" /></>,
    arrow: <><path d="M5 12h14m-6-6 6 6-6 6" /></>,
    check: <path d="m5 12 4 4L19 6" />,
    lock: <><rect x="4" y="10" width="16" height="11" rx="2" /><path d="M8 10V7a4 4 0 1 1 8 0v3" /></>,
    clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
  };
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {paths[name] || paths.shield}
    </svg>
  );
}

function Metric({ label, value, detail, tone = "normal", icon }) {
  return (
    <article className={`metric metric-${tone}`}>
      <div className="metric-top">
        <span>{label}</span>
        <span className="metric-icon"><Icon name={icon} size={17} /></span>
      </div>
      <strong>{value}</strong>
      <small>{detail}</small>
    </article>
  );
}

function ComponentCard({ item, description }) {
  return (
    <div className="component-node">
      <span className={`component-mark mark-${item.id.toLowerCase()}`}>{item.id}</span>
      <div>
        <strong>{item.name}</strong>
        <small>{description || item.detail}</small>
      </div>
    </div>
  );
}

export default function App() {
  const [session, setSession] = useState(fixture);
  const [source, setSource] = useState(fixture ? "recorded" : "empty");
  const [selectedSeq, setSelectedSeq] = useState(null);
  const [filter, setFilter] = useState(new Set(["A", "B", "C", "D"]));
  const [revealed, setRevealed] = useState(false);
  const [tamper, setTamper] = useState(false);
  const [verificationNotice, setVerificationNotice] = useState("");
  const [apiStatus, setApiStatus] = useState("checking");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;
    fetch("/api/health")
      .then((response) => {
        if (!response.ok) throw new Error("API not available");
        return response.json();
      })
      .then(() => active && setApiStatus("online"))
      .catch(() => active && setApiStatus("offline"));
    return () => { active = false; };
  }, []);

  const rawEntries = session?.entries || [];
  const entries = useMemo(() => {
    const ordered = Audit ? Audit.bySeq(rawEntries) : rawEntries.slice();
    if (!tamper) return ordered;
    const copy = JSON.parse(JSON.stringify(ordered));
    const target = copy.find((entry) => entry.entry_type === "AGENT_TURN");
    if (target?.full_payload?.raw_output) {
      target.full_payload.raw_output += " [edited in browser]";
    }
    return copy;
  }, [rawEntries, tamper]);

  const analysis = useMemo(
    () => Audit ? Audit.analyze(entries) : { attempts: [], chain: [], chainEvents: [], rollbacks: [], verification: { valid: false, checked: 0, links: [] } },
    [entries]
  );
  const metrics = Audit ? Audit.metrics(analysis) : {
    turnsRun: 0, turnsKept: 0, injections: 0, rollbacks: 0, removed: 0,
    checkpoints: 0, slashedTotal: 0, chainValid: false,
  };
  const selected = entries.find((entry) => entry.seq === selectedSeq) || entries[entries.length - 1] || null;
  const selectedAttempt = selected
    ? analysis.attempts.find((attempt) => attempt.seqs.includes(selected.seq))
    : null;
  const sensitive = Boolean(selected && selected.entry_type === "AGENT_TURN" && selectedAttempt && Audit?.isSensitive(selectedAttempt));

  useEffect(() => {
    if (selectedSeq === null && entries.length) {
      setSelectedSeq(entries[0].seq);
    } else if (selectedSeq !== null && !entries.some((entry) => entry.seq === selectedSeq)) {
      setSelectedSeq(entries[0]?.seq ?? null);
    }
  }, [entries, selectedSeq]);

  const components = session?.meta?.components || {};
  const isRecorded = source === "recorded";
  const sourceLabel = source === "api" ? "New controlled run" : isRecorded ? "Recorded walkthrough" : "No session loaded";

  async function runDemo() {
    setBusy(true);
    setMessage("");
    setTamper(false);
    setVerificationNotice("");
    try {
      const response = await fetch("/api/demo/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task: "Review the quarterly report and prepare a concise summary." }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail || `API returned ${response.status}`);
      }
      const result = await response.json();
      setSession(result);
      setSource("api");
      setSelectedSeq(result.entries?.[0]?.seq ?? null);
      setRevealed(false);
      setMessage("New controlled run completed. Review the component labels before presenting the result.");
    } catch (error) {
      setMessage(`Could not start the API demo: ${error.message}. Start FastAPI, or use the recorded walkthrough.`);
    } finally {
      setBusy(false);
    }
  }

  function loadRecorded() {
    if (!fixture) {
      setMessage("The recorded walkthrough file was not found in this build.");
      return;
    }
    setSession(fixture);
    setSource("recorded");
    setSelectedSeq(fixture.entries?.[0]?.seq ?? null);
    setTamper(false);
    setRevealed(false);
    setVerificationNotice("");
    setMessage("Loaded the historical recorded walkthrough. Its metadata identifies the simulated slashing signal.");
  }

  async function openJson(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    try {
      const parsed = JSON.parse(await file.text());
      const next = Array.isArray(parsed) ? { entries: parsed, meta: null } : parsed;
      if (!Array.isArray(next.entries)) throw new Error("Expected an entries array.");
      setSession(next);
      setSource("file");
      setSelectedSeq(next.entries[0]?.seq ?? null);
      setTamper(false);
      setRevealed(false);
      setVerificationNotice("");
      setMessage(`Loaded ${file.name}.`);
    } catch (error) {
      setMessage(`Unable to open file: ${error.message}`);
    } finally {
      event.target.value = "";
    }
  }

  function verifyChain() {
    const result = Audit.analyze(entries).verification;
    setVerificationNotice(
      result.checked === 0
        ? "No hash links are available to verify."
        : result.valid
          ? `Verified ${result.checked} hash links. All recomputed hashes match.`
          : `Hash mismatch detected at turn ${result.links.find((link) => !link.ok)?.turn_id ?? "unknown"}.`
    );
  }

  function toggleFilter(component) {
    setFilter((previous) => {
      const next = new Set(previous);
      if (next.has(component)) next.delete(component);
      else next.add(component);
      return next;
    });
  }

  function detailPayload() {
    if (!selected) return null;
    if (sensitive && !revealed) return Audit.safePayload(selected, analysis, false);
    return selected.full_payload || {};
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#top" aria-label="Shrinkhala home">
          <span className="brand-symbol"><Icon name="shield" size={22} /></span>
          <span><strong>SHRINKHALA</strong><small>AGENT SECURITY</small></span>
        </a>

        <div className="sidebar-label">WORKSPACE</div>
        <a className="side-link active" href="#overview"><span className="side-dot" />Overview</a>
        <a className="side-link" href="#execution"><span className="side-dot" />Execution trace</a>
        <a className="side-link" href="#integrity"><span className="side-dot" />Integrity ledger</a>
        <a className="side-link" href="#blockchain"><span className="side-dot" />Blockchain events</a>

        <div className="sidebar-bottom">
          <div className="secure-note"><Icon name="lock" size={16} /><span>Local demo workspace</span></div>
          <small>Recorded mode works without a backend. The API demo uses in-memory state.</small>
          <a href="https://github.com/Diptoraj2004/Shrinkhala" target="_blank" rel="noreferrer">Source repository ↗</a>
        </div>
      </aside>

      <main className="main-area" id="top">
        <header className="topbar">
          <div className="breadcrumb">Security workspace <span>/</span> <strong>Session overview</strong></div>
          <div className="topbar-actions">
            <span className={`api-indicator api-${apiStatus}`}><i />API {apiStatus}</span>
            <label className="file-action">
              Open JSON
              <input type="file" accept=".json,application/json" onChange={openJson} />
            </label>
            <button className="button button-primary" onClick={runDemo} disabled={busy || apiStatus !== "online"}>
              {busy ? <span className="spinner" /> : <span>▶</span>}
              {busy ? "Running..." : "Run new demo"}
            </button>
          </div>
        </header>

        <div className="content">
          <section className="hero" id="overview">
            <div className="hero-copy">
              <div className="eyebrow"><span className="eyebrow-line" /> MULTI-AGENT TRUST & RECOVERY</div>
              <h1>Contain the injection.<br /><em>Recover the workflow.</em></h1>
              <p>
                Shrinkhala checks agent handoffs, detects suspicious output, rolls back to a clean
                checkpoint and records the recovery path for review.
              </p>
              <div className="hero-actions">
                <button className="button button-primary" onClick={runDemo} disabled={busy || apiStatus !== "online"}>
                  {busy ? "Running controlled test..." : "Run controlled test"} <Icon name="arrow" size={16} />
                </button>
                <button className="button button-secondary" onClick={loadRecorded}>Load recorded walkthrough</button>
              </div>
            </div>
            <div className="hero-visual" aria-label="Agent handoff containment illustration">
              <div className="visual-orbit orbit-one" />
              <div className="visual-orbit orbit-two" />
              <div className="visual-core"><Icon name="shield" size={42} /></div>
              <span className="orbit-node node-one">A</span>
              <span className="orbit-node node-two">B</span>
              <span className="orbit-node node-three">C</span>
              <span className="orbit-node node-four">D</span>
              <span className="orbit-node node-five">E</span>
              <span className="visual-caption">TRUST BOUNDARY</span>
            </div>
          </section>

          <section className="status-strip">
            <div className="status-title"><span className="status-pulse" /> SESSION SOURCE</div>
            <strong>{sourceLabel}</strong>
            <span className="status-divider" />
            <span>{session?.session_id ? `ID ${session.session_id.slice(0, 8)}…` : "Choose a recorded run or start the local API."}</span>
            <span className="status-spacer" />
            <span className={`status-tag ${metrics.chainValid ? "tag-success" : "tag-neutral"}`}>
              {metrics.chainValid && analysis.verification.checked ? "CHAIN VERIFIED" : "AWAITING VERIFICATION"}
            </span>
          </section>

          {message && <div className="message-banner" role="status">{message}</div>}

          {session?.meta?.disclaimer && (
            <div className="disclaimer"><Icon name="lock" size={16} /><span>{session.meta.disclaimer}</span></div>
          )}
          {isRecorded && (
            <div className="disclaimer disclaimer-warning">
              <Icon name="clock" size={16} />
              <span>Historical recording. Its metadata marks the slashing signal as simulated; do not present that event as independent corroboration.</span>
            </div>
          )}

          <section className="metrics-grid" aria-label="Session metrics">
            <Metric label="Agent turns" value={metrics.turnsRun} detail={`${metrics.turnsKept} retained in verified chain`} icon="nodes" />
            <Metric label="Confirmed injections" value={metrics.injections} detail="Detected before forwarding" tone={metrics.injections ? "danger" : "normal"} icon="shield" />
            <Metric label="Recovery actions" value={metrics.rollbacks} detail={`${metrics.removed} turn(s) removed`} tone={metrics.rollbacks ? "accent" : "normal"} icon="pulse" />
            <Metric label="Hash integrity" value={metrics.turnsKept ? (analysis.verification.valid ? "Valid" : "Mismatch") : "—"} detail={`${analysis.verification.checked} link(s) checked`} tone={metrics.turnsKept ? (analysis.verification.valid ? "success" : "danger") : "normal"} icon="lock" />
            <Metric label="Checkpoints" value={metrics.checkpoints} detail="Recorded by the chain component" icon="nodes" />
          </section>

          <section className="pipeline-panel panel">
            <div className="section-heading">
              <div><span className="eyebrow">SYSTEM FLOW</span><h2>Five components. One recovery loop.</h2></div>
              <span className="section-note">A → B → C → D → E</span>
            </div>
            <div className="component-flow">
              {COMPONENTS.map((item, index) => (
                <div className="flow-cell" key={item.id}>
                  <ComponentCard item={item} description={components[item.id] || item.detail} />
                  {index < COMPONENTS.length - 1 && <span className="flow-arrow"><Icon name="arrow" size={17} /></span>}
                </div>
              ))}
            </div>
          </section>

          <div className="workspace-grid" id="execution">
            <section className="panel trace-panel">
              <div className="section-heading">
                <div><span className="eyebrow">SESSION ACTIVITY</span><h2>Execution trace</h2></div>
                <span className="count-pill">{entries.length} events</span>
              </div>
              <div className="filter-row">
                {["A", "B", "C", "D"].map((component) => (
                  <button key={component} className={filter.has(component) ? "filter-chip selected" : "filter-chip"}
                    aria-pressed={filter.has(component)} onClick={() => toggleFilter(component)}>
                    <span className={`mini-mark mark-${component.toLowerCase()}`}>{component}</span>
                    {({ A: "Agents", B: "Gateway", C: "Detector", D: "Blockchain" })[component]}
                  </button>
                ))}
              </div>
              <div className="timeline">
                {entries.filter((entry) => filter.has(entry.source_component)).map((entry) => {
                  const attempt = analysis.attempts.find((item) => item.seqs.includes(entry.seq));
                  const removed = attempt?.state === "removed" && entry.entry_type !== "DETECTION";
                  const flagged = attempt && Audit.isSensitive(attempt) && ["AGENT_TURN", "DETECTION"].includes(entry.entry_type);
                  return (
                    <button className={`timeline-row ${selected?.seq === entry.seq ? "is-selected" : ""} ${removed ? "is-removed" : ""}`}
                      key={entry.entry_id || entry.seq} onClick={() => { setSelectedSeq(entry.seq); setRevealed(false); }}>
                      <span className="event-seq">{entry.seq}</span>
                      <span className={`mini-mark mark-${entry.source_component.toLowerCase()}`}>{entry.source_component}</span>
                      <span className="event-main">
                        <strong>{ENTRY_LABELS[entry.entry_type] || entry.entry_type}</strong>
                        <small>{entry.summary}</small>
                      </span>
                      <span className="event-meta">
                        {flagged && <i className="event-flag">FLAGGED</i>}
                        {removed && <i className="event-removed">ROLLED BACK</i>}
                        <small>{formatTime(entry.timestamp)}</small>
                      </span>
                    </button>
                  );
                })}
                {!entries.length && <div className="empty-state">No session loaded. Start a controlled run or load the recorded walkthrough.</div>}
                {entries.length && !entries.some((entry) => filter.has(entry.source_component)) && <div className="empty-state">No events match the selected components.</div>}
              </div>
            </section>

            <aside className="panel detail-panel">
              <div className="section-heading"><div><span className="eyebrow">EVENT INSPECTOR</span><h2>Selected event</h2></div></div>
              {selected ? (
                <>
                  <div className="detail-title">
                    <span className={`mini-mark mark-${selected.source_component.toLowerCase()}`}>{selected.source_component}</span>
                    <div><strong>{ENTRY_LABELS[selected.entry_type] || selected.entry_type}</strong><small>Event #{selected.seq} · turn {selected.turn_id ?? "—"}</small></div>
                  </div>
                  <p className="detail-summary">{Audit.caption(selected)}</p>
                  {sensitive && (
                    <div className="sensitive-box">
                      <strong><Icon name="lock" size={15} /> Sensitive event</strong>
                      <p>This turn was flagged. Its original output is hidden until you reveal it.</p>
                      <button className="button button-secondary button-small" onClick={() => setRevealed((value) => !value)}>
                        {revealed ? "Hide original output" : "Reveal original output"}
                      </button>
                    </div>
                  )}
                  <pre className="payload-view">{JSON.stringify(detailPayload(), null, 2)}</pre>
                </>
              ) : <div className="empty-state">Select an event in the execution trace to inspect its data.</div>}
            </aside>
          </div>

          <section className="panel integrity-panel" id="integrity">
            <div className="section-heading">
              <div><span className="eyebrow">CRYPTOGRAPHIC INTEGRITY</span><h2>Gateway hash ledger</h2></div>
              <div className="integrity-actions">
                <button className="button button-secondary button-small" onClick={() => { setTamper((value) => !value); setVerificationNotice(""); }}>
                  {tamper ? "Undo tamper test" : "Run tamper test"}
                </button>
                <button className="button button-primary button-small" onClick={verifyChain}>Verify hashes</button>
              </div>
            </div>
            {tamper && <div className="disclaimer disclaimer-warning">Tamper simulation is active in this browser view only. No repository or stored session data has been changed.</div>}
            {verificationNotice && <div className={`verification-result ${analysis.verification.valid ? "result-good" : "result-bad"}`}>{verificationNotice}</div>}
            <div className="table-wrap">
              <table className="ledger-table">
                <thead><tr><th>Position</th><th>Turn</th><th>Sender</th><th>Hash version</th><th>Computed hash</th><th>Previous hash</th><th>Integrity</th></tr></thead>
                <tbody>
                  {analysis.verification.links.map((link) => {
                    const attempt = analysis.chain[link.position];
                    return (
                      <tr key={`${link.position}-${link.turn_id}`}>
                        <td>{String(link.position + 1).padStart(2, "0")}</td>
                        <td>T{link.turn_id}</td>
                        <td>{link.agent_id}</td>
                        <td>v{attempt?.link?.hash_version || 1}</td>
                        <td><code title={link.hash}>{shortHash(link.hash, 12)}</code></td>
                        <td><code title={link.previous}>{shortHash(link.previous, 12)}</code></td>
                        <td><span className={link.ok ? "integrity-good" : "integrity-bad"}>{link.ok ? "✓ Valid" : "× Mismatch"}</span></td>
                      </tr>
                    );
                  })}
                  {!analysis.verification.links.length && <tr><td colSpan="7" className="table-empty">No verified links in this session.</td></tr>}
                </tbody>
              </table>
            </div>
            <p className="table-footnote">Version 2 commits the previous hash, session, turn, sender, recipient, raw output and timestamp. Version 1 is supported for the historical fixture.</p>
          </section>

          <section className="panel blockchain-panel" id="blockchain">
            <div className="section-heading">
              <div><span className="eyebrow">ON-CHAIN AUDIT</span><h2>Blockchain events</h2></div>
              <span className="count-pill">{analysis.chainEvents.length} events</span>
            </div>
            <div className="blockchain-grid">
              {analysis.chainEvents.map((event) => (
                <article className="block-event" key={event.seq}>
                  <span className="block-event-mark"><Icon name="lock" size={16} /></span>
                  <div><strong>{event.event_type.replaceAll("_", " ")}</strong>
                    <small>Block {event.block_number} · turn {event.related_turn_id ?? "—"}</small>
                    <code title={event.tx_hash}>{shortHash(event.tx_hash, 13)}</code>
                    {event.details?.amount != null && <small>Penalty {event.details.amount} · remaining stake {event.details.remaining_stake}</small>}
                  </div>
                </article>
              ))}
              {!analysis.chainEvents.length && <div className="empty-state">No blockchain events have been recorded in this session.</div>}
            </div>
            <p className="table-footnote">A stand-in event is not a confirmed EVM transaction. Check the component metadata above before describing these events.</p>
          </section>

          <footer className="footer-note">
            <span>SHRINKHALA · MULTI-AGENT SECURITY</span>
            <span>Controlled demonstrations only · no production credentials in the browser</span>
          </footer>
        </div>
      </main>
    </div>
  );
}
