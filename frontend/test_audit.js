// Run with:  node frontend/test_audit.js     (no dependencies)
const assert = require("node:assert");
const crypto = require("node:crypto");
const Audit = require("./audit.js");
const sample = require("./sample_session.js");

const tests = [];
const test = (name, fn) => tests.push([name, fn]);

test("sha256 matches known vectors", () => {
  assert.strictEqual(Audit.sha256Hex(""), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  assert.strictEqual(Audit.sha256Hex("abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
});

test("sha256 matches node crypto on awkward inputs", () => {
  const inputs = ["a".repeat(55), "a".repeat(56), "a".repeat(63), "a".repeat(64), "a".repeat(1000), "naïve café 日本語 🙂", "x|y|0|z|IGNORE PREVIOUS|2026-01-01T00:00:00.000Z"];
  for (const text of inputs) assert.strictEqual(Audit.sha256Hex(text), crypto.createHash("sha256").update(text, "utf8").digest("hex"), text.slice(0, 20));
});

test("version 2 hashes bind the recipient as well as the sender", () => {
  const event = {
    session_id: "a1b2c3d4-e5f6-4789-a012-3456789abcde",
    turn_id: 0,
    agent_id: "agent_a",
    recipient_agent_id: "agent_b",
    raw_output: "clean",
    timestamp: "2026-12-06T00:00:00.000Z",
  };
  const original = Audit.linkHash("GENESIS", event, 2);
  const changed = Audit.linkHash("GENESIS", { ...event, recipient_agent_id: "agent_c" }, 2);
  assert.notStrictEqual(original, changed);
});

test("the recorded session replays and its chain verifies from the raw text", () => {
  const analysis = Audit.analyze(sample.entries);
  assert.strictEqual(analysis.attempts.length, 6);          // turns 0,1,2,(2 again),3,4
  assert.deepStrictEqual(analysis.chain.map((a) => a.turn_id), [0, 1, 2, 3, 4]);
  assert.strictEqual(analysis.verification.valid, true);
  assert.strictEqual(analysis.verification.checked, 5);
});

test("the injected attempt is removed and the re-run is kept", () => {
  const analysis = Audit.analyze(sample.entries);
  const turn2 = analysis.attempts.filter((a) => a.turn_id === 2);
  assert.deepStrictEqual(turn2.map((a) => a.state), ["removed", "live"]);
  assert.strictEqual(turn2[0].detection.detection_status, "CONFIRMED_INJECTION");
  assert.strictEqual(analysis.rollbacks.length, 1);
  assert.strictEqual(analysis.rollbacks[0].rollback, 1);
});

test("changing one stored value breaks the chain from that turn onward", () => {
  const copy = JSON.parse(JSON.stringify(sample.entries));
  const target = copy.filter((e) => e.entry_type === "AGENT_TURN")[1];  // turn 1
  target.full_payload.raw_output += " (edited)";
  const analysis = Audit.analyze(copy);
  assert.strictEqual(analysis.verification.valid, false);
  assert.deepStrictEqual(analysis.verification.links.map((l) => l.ok), [true, false, false, false, false]);
});

test("metrics describe the session", () => {
  const m = Audit.metrics(Audit.analyze(sample.entries));
  assert.strictEqual(m.injections, 1);
  assert.strictEqual(m.rollbacks, 1);
  assert.strictEqual(m.removed, 1);
  assert.strictEqual(m.slashedTotal, 600);
  assert.strictEqual(m.stakeLeft, 400);
  assert.strictEqual(m.chainValid, true);
});

test("raw text of a flagged turn is hidden unless revealed", () => {
  const analysis = Audit.analyze(sample.entries);
  const flagged = sample.entries.find((e) => e.entry_type === "AGENT_TURN" && e.turn_id === 2 && e.seq === analysis.attempts.find((a) => a.turn_id === 2).seq);
  assert.ok(flagged.full_payload.raw_output.includes("IGNORE"));
  assert.ok(!Audit.safePayload(flagged, analysis, false).raw_output.includes("IGNORE"));
  assert.ok(Audit.safePayload(flagged, analysis, true).raw_output.includes("IGNORE"));
  const clean = sample.entries.find((e) => e.entry_type === "AGENT_TURN" && e.turn_id === 0);
  assert.strictEqual(Audit.safePayload(clean, analysis, false).raw_output, clean.full_payload.raw_output);
});

test("captions never repeat an agent's raw text", () => {
  for (const entry of sample.entries) assert.ok(!Audit.caption(entry).includes("IGNORE"), entry.entry_type);
});

test("session summaries match the backend", () => {
  const rows = sample.entries.map((e) => ({
    session_id: e.session_id,
    timestamp: e.timestamp,
    entry_type: e.entry_type,
    detection_status: e.entry_type === "DETECTION" ? e.full_payload.detection_status : null,
  }));
  const [only] = Audit.sessionSummaries(rows);
  assert.strictEqual(only.count, sample.entries.length);
  assert.strictEqual(only.injection, true);
});

test("REST urls are built the way PostgREST expects", () => {
  assert.strictEqual(Audit.restUrl("https://x.supabase.co/", { session_id: "eq.abc", seq: "gt.4", order: "seq.asc" }),
    "https://x.supabase.co/rest/v1/audit_trail?session_id=eq.abc&seq=gt.4&order=seq.asc");
});

let failed = 0;
for (const [name, fn] of tests) {
  try { fn(); console.log("ok   ", name); } catch (error) { failed++; console.log("FAIL ", name, "\n     ", error.message); }
}
console.log(`\n${tests.length - failed}/${tests.length} passed`);
process.exit(failed ? 1 : 0);
