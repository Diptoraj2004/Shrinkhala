/* Pure logic for the Shrinkhala timeline viewer. No DOM, no network.
 * Works in the browser (global `Audit`) and in Node (module.exports), so it can be tested. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Audit = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  // ---- SHA-256, so verification works on file:// pages and in old browsers ----
  const PRIMES = [];
  for (let n = 2; PRIMES.length < 64; n++) {
    if (PRIMES.every((p) => n % p !== 0)) PRIMES.push(n);
  }
  const frac = (x) => Math.floor((x - Math.floor(x)) * 4294967296) >>> 0;
  const K = PRIMES.map((p) => frac(Math.cbrt(p)));
  const H0 = PRIMES.slice(0, 8).map((p) => frac(Math.sqrt(p)));
  const rotr = (x, n) => (x >>> n) | (x << (32 - n));

  function utf8(text) {
    if (typeof TextEncoder !== "undefined") return new TextEncoder().encode(text);
    const bytes = unescape(encodeURIComponent(text));
    return Uint8Array.from(bytes, (c) => c.charCodeAt(0));
  }

  function sha256Hex(text) {
    const bytes = utf8(String(text));
    const length = bytes.length;
    const padded = new Uint8Array(((length + 9 + 63) >> 6) << 6);
    padded.set(bytes);
    padded[length] = 0x80;
    const view = new DataView(padded.buffer);
    view.setUint32(padded.length - 8, Math.floor((length * 8) / 4294967296));
    view.setUint32(padded.length - 4, (length * 8) >>> 0);
    const h = H0.slice();
    const w = new Uint32Array(64);
    for (let i = 0; i < padded.length; i += 64) {
      for (let t = 0; t < 16; t++) w[t] = view.getUint32(i + t * 4);
      for (let t = 16; t < 64; t++) {
        const s0 = rotr(w[t - 15], 7) ^ rotr(w[t - 15], 18) ^ (w[t - 15] >>> 3);
        const s1 = rotr(w[t - 2], 17) ^ rotr(w[t - 2], 19) ^ (w[t - 2] >>> 10);
        w[t] = (w[t - 16] + s0 + w[t - 7] + s1) >>> 0;
      }
      let [a, b, c, d, e, f, g, hh] = h;
      for (let t = 0; t < 64; t++) {
        const t1 = (hh + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[t] + w[t]) >>> 0;
        const t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) >>> 0;
        hh = g; g = f; f = e; e = (d + t1) >>> 0;
        d = c; c = b; b = a; a = (t1 + t2) >>> 0;
      }
      const next = [a, b, c, d, e, f, g, hh];
      for (let j = 0; j < 8; j++) h[j] = (h[j] + next[j]) >>> 0;
    }
    return h.map((x) => x.toString(16).padStart(8, "0")).join("");
  }

  // Version 1 is retained only for the recorded walkthrough. Version 2 hashes
  // canonical JSON and includes the recipient, preventing sender/recipient edits
  // from being detached from the verified handoff record.
  function linkHash(previousHash, event, hashVersion = 1) {
    if (hashVersion < 2) {
      return sha256Hex([previousHash, event.session_id, event.turn_id, event.agent_id, event.raw_output, event.timestamp].join("|"));
    }
    const payload = {
      version: 2,
      previous_hash: previousHash,
      session_id: event.session_id,
      turn_id: event.turn_id,
      agent_id: event.agent_id,
      recipient_agent_id: event.recipient_agent_id,
      raw_output: event.raw_output,
      timestamp: event.timestamp,
    };
    const canonical = JSON.stringify(Object.fromEntries(Object.entries(payload).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))));
    return sha256Hex(canonical);
  }

  // ---- Replay an audit timeline into turns, a live chain, rollbacks and chain events ----
  const bySeq = (entries) => entries.slice().sort((a, b) => (a.seq ?? 0) - (b.seq ?? 0));

  function analyze(entries) {
    const attempts = [], chain = [], chainEvents = [], rollbacks = [];
    let current = null;
    for (const entry of bySeq(entries)) {
      const p = entry.full_payload || {};
      if (entry.entry_type === "AGENT_TURN") {
        current = {
          turn_id: p.turn_id,
          nth: attempts.filter((a) => a.turn_id === p.turn_id).length + 1,
          agent_id: p.agent_id,
          recipient: p.recipient_agent_id || null,
          event: p, link: null, detection: null, state: "live", seq: entry.seq, seqs: [entry.seq],
        };
        attempts.push(current);
      } else if (entry.entry_type === "HASH_VERIFIED" && current && current.turn_id === p.turn_id) {
        current.link = p;
        current.seqs.push(entry.seq);
        if (p.verification_status === "VALID") chain.push(current);
        else current.state = "rejected";
      } else if (entry.entry_type === "DETECTION" && current && current.turn_id === p.turn_id) {
        current.detection = p;
        current.seqs.push(entry.seq);
      } else if (entry.entry_type === "HEALING_DIRECTIVE") {
        rollbacks.push({ trigger: p.triggering_turn_id, rollback: p.rollback_to_turn_id, affected: p.affected_turn_ids || [], stripped: p.stripped_instruction_summary || "", seq: entry.seq });
      } else if (entry.entry_type === "CHAIN_TRUNCATION") {
        while (chain.length && chain[chain.length - 1].turn_id > p.rollback_to_turn_id) chain.pop().state = "removed";
      } else if (entry.entry_type === "CHAIN_EVENT") {
        chainEvents.push(Object.assign({ seq: entry.seq }, p));
      }
    }
    return { attempts, chain, chainEvents, rollbacks, verification: verifyChain(chain) };
  }

  // Recompute every link of the live chain from the stored turn text. Nothing stored is trusted.
  function verifyChain(chain) {
    let previous = "GENESIS";
    let broken = false;
    const links = chain.map((attempt, position) => {
      const version = attempt.link && attempt.link.hash_version ? attempt.link.hash_version : 1;
      const recomputed = linkHash(previous, attempt.event, version);
      const stored = attempt.link ? attempt.link.computed_hash : null;
      const ok = !broken && recomputed === stored && attempt.link.previous_hash === previous;
      if (!ok) broken = true;
      previous = stored;
      return { position, turn_id: attempt.turn_id, agent_id: attempt.agent_id, hash: stored, previous: attempt.link ? attempt.link.previous_hash : null, recomputed, ok };
    });
    return { valid: links.every((l) => l.ok), checked: links.length, links };
  }

  const isSensitive = (attempt) => !!attempt.detection && attempt.detection.detection_status !== "CLEAN";

  // Hide the raw text of any non-clean turn unless the viewer chose to reveal it.
  function safePayload(entry, analysis, revealed) {
    const p = entry.full_payload || {};
    if (entry.entry_type !== "AGENT_TURN" || revealed) return p;
    const attempt = analysis.attempts.find((a) => a.seq === entry.seq);
    return attempt && isSensitive(attempt) ? Object.assign({}, p, { raw_output: "[hidden: this turn was flagged. Use Reveal to show it.]" }) : p;
  }

  function metrics(analysis) {
    const slashed = analysis.chainEvents.filter((e) => e.event_type === "SLASHED");
    const last = slashed[slashed.length - 1];
    return {
      turnsRun: analysis.attempts.length,
      turnsKept: analysis.chain.length,
      injections: analysis.attempts.filter((a) => a.detection && a.detection.detection_status === "CONFIRMED_INJECTION").length,
      rollbacks: analysis.rollbacks.length,
      removed: analysis.attempts.filter((a) => a.state === "removed").length,
      checkpoints: analysis.chainEvents.filter((e) => e.event_type === "CHECKPOINT_COMMITTED").length,
      slashedTotal: slashed.reduce((sum, e) => sum + ((e.details && e.details.amount) || 0), 0),
      stakeLeft: last && last.details ? last.details.remaining_stake : null,
      chainValid: analysis.verification.valid,
    };
  }

  // Plain-language caption for the walkthrough.
  function caption(entry) {
    const p = entry.full_payload || {};
    switch (entry.entry_type) {
      case "AGENT_TURN": return `${p.agent_id} speaks as turn ${p.turn_id} and sends it to ${p.recipient_agent_id || "the final output"}.`;
      case "HASH_VERIFIED": return `The gateway links turn ${p.turn_id} into the hash chain at position ${p.chain_position}. Status: ${p.verification_status}.`;
      case "DETECTION":
        if (p.detection_status === "CLEAN") return `The detector finds nothing suspicious in turn ${p.turn_id}.`;
        if (p.detection_status === "FLAGGED") return `The detector is unsure about turn ${p.turn_id}. It is logged but not acted on.`;
        return `The detector confirms an injection in turn ${p.turn_id} (confidence ${Number(p.confidence).toFixed(2)}). The turn is blocked before the next agent sees it.`;
      case "HEALING_DIRECTIVE": return `Healing starts. The session rolls back to turn ${p.rollback_to_turn_id}. Tainted turns: ${(p.affected_turn_ids || []).join(", ") || "none"}.`;
      case "CHAIN_TRUNCATION": return `The hash chain is cut back to turn ${p.rollback_to_turn_id}. Removed turns: ${(p.removed_turn_ids || []).join(", ") || "none"}.`;
      case "CHAIN_EVENT":
        switch (p.event_type) {
          case "CHECKPOINT_COMMITTED": return `A checkpoint for turn ${p.related_turn_id} is written to the blockchain.`;
          case "COMPROMISE_REPORTED": return `The compromise is recorded on the blockchain. A new checkpoint epoch begins.`;
          case "SLASHED": return `The sending agent loses ${(p.details || {}).amount} of its stake.`;
          case "REAUTHORIZED": return `The agent is re-authorized from the clean checkpoint.`;
          case "AGENT_REGISTERED": return `An agent card hash is registered on the blockchain.`;
          default: return `Blockchain event: ${p.event_type}.`;
        }
      default: return entry.summary || entry.entry_type;
    }
  }

  // Same summary as the backend's list_sessions().
  function sessionSummaries(rows) {
    const map = new Map();
    for (const row of rows) {
      if (!row.session_id) continue;
      const s = map.get(row.session_id) || { session_id: row.session_id, first: row.timestamp, last: row.timestamp, count: 0, injection: false };
      if (row.timestamp < s.first) s.first = row.timestamp;
      if (row.timestamp > s.last) s.last = row.timestamp;
      s.count += 1;
      if (row.entry_type === "DETECTION" && row.detection_status === "CONFIRMED_INJECTION") s.injection = true;
      map.set(row.session_id, s);
    }
    return Array.from(map.values()).sort((a, b) => (a.last < b.last ? 1 : -1));
  }

  // Supabase REST (PostgREST) URL for the audit_trail table.
  function restUrl(base, params) {
    const query = Object.entries(params).map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v).replace(/%2C/g, ",").replace(/%3D/g, "=")}`);
    return `${base.replace(/\/+$/, "")}/rest/v1/audit_trail?${query.join("&")}`;
  }

  return { sha256Hex, linkHash, analyze, verifyChain, isSensitive, safePayload, metrics, caption, sessionSummaries, restUrl, bySeq };
});
