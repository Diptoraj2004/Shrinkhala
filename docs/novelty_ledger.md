# Novelty ledger

A claim goes into the README, slides or paper only when its row is marked supported by reproducible evidence. Do not claim "first", "novel" or "state of the art". Scope every statement to the searches and experiments actually completed.

Last updated 2026-12-06. No contribution below is currently marked supported. The implementation now has additional property-based test code, but those tests have not yet been executed in this environment and do not establish a novelty claim by themselves.

| ID | Claim, as narrow as possible | Closest prior work | Evidence still required | Current status |
|---|---|---|---|---|
| N1 | Injection-triggered rollback with executable safety invariants I1–I5 that reject unsafe pruning. | PropGuard (learned repair/replay), REVISE, DART (rollback certificates), Replicating Belief (proofs, not injection-specific). | Run the 250-example Hypothesis property test and targeted I1–I5 mutation tests; compare false-prune/leak outcomes against the closest relevant rollback/repair baselines on the same scenarios. | Test code added; execution and baseline comparison pending. Unsupported. |
| N2 | Epoch-versioned write-once on-chain checkpoints that allow a session to continue after rollback without rewriting committed history. | Agent Flight Recorder (anchoring), CONTINUUM (hash-chained log). | Run the relevant Component D self-tests on Anvil; test repeated/double rollback; measure gas and transaction counts by event type; search prior work specifically for epoch-versioned rollback checkpoints. | Implementation and self-test code exist; independent run, measurements and focused prior-work search pending. Unsupported. |
| N3 | Confidence-graded penalties, with a confirmed detector result required before any penalty can be applied. | BLOCKS, ERC-8004 ecosystem, AgentCity. | Calibrate detector confidence on a verified held-out dataset; report reliability/Brier or ECE where justified; perform tier sensitivity analysis; implement and independently review a real second-signal provider before claiming two-signal operation. | Detector confidence is not calibrated; no independent second-signal provider is wired. Unsupported. |
| N4 | Rebuild the agent session from committed clean state so a rejected branch cannot survive in the resumed context. | Aborted but Not Forgotten. | Verify the resume context with an isolated, reproducible agent test; separately measure model/cache behaviour if claiming protection against cache reuse. | Existing tests cover retained events/context; cache-level evidence is not available. Future work. |
| N5 | Agent Card hash registration on chain. | ERC-8004, Concordium agent cards, A2A signed cards, BlockA2A. | No novelty experiment is planned; cite prior work and describe this as an integration feature only. | Do not claim as novel. |
| N6 | The recovery loop operates during a live multi-agent run rather than only after an incident. | HANSARD (post-incident forensic replay). | Preserve a reproducible end-to-end run record with component labels, tool/model settings, and per-turn latency; distinguish mock agents from model-backed agents. | Demonstrated only with mock agents in the existing smoke experiment. Do not generalize to real-model behaviour. |

## Do not claim

- That a hash chain plus on-chain anchoring is new.
- That Agent Card hashing is new.
- That detect, trace, repair and replay is new without a specific measured distinction.
- Detection accuracy or calibration until a licensed, version-pinned held-out evaluation has actually run.
- Independent corroboration from the demo-only simulated second-signal flag.
- End-to-end real-agent behaviour from a mock-agent smoke experiment.

## Existing smoke experiment

The tracked pipeline experiment is a handwritten-payload smoke test using mock agents and a stand-in blockchain. It can demonstrate pipeline control flow and rollback mechanics for the cases it catches. It is not a held-out detector benchmark, a real-model agent evaluation, or a blockchain gas measurement. The external-payload mode now requires a source description so generated reports can identify provenance.

## Dataset and evaluation reference

Use `eval/DATASET_PLAN.md` for candidate sources, provenance categories, licensing/split caveats and separate evaluation tracks. Do not pool synthetic, human-generated, curated, simulated, or repository-content results into one headline metric. Raw rows and exported payloads remain outside Git.
