# Shrinkhala project state

## Repository baseline

The integration-fix branch was created from `main` at commit `c0a48f6ef81a205928c612614932539598dc4460` (6 December 2026). The branch is intended for reviewed technical corrections; `main` remains unchanged until a pull request is reviewed and merged.

Repository: https://github.com/Diptoraj2004/Shrinkhala

## Architecture and current boundaries

| Area | Current implementation | Remaining verification |
|---|---|---|
| A — Agent swarm | `src/shrinkhala_swarm/`; run/session events, halt and resume, mock and optional model-backed agents | Integrated tests for context preservation, recipient validation, and clean resume |
| B — Gateway | `src/shrinkhala_gateway/`; existing public models/service plus the integration chain adapter | Hash coverage, invalid-turn handling, snapshot immutability, truncation and resumed chaining |
| C — Detection/healing | `src/shrinkhala_detection/`; normalized weighted detector, forward taint tracing, pruning, invariants I1–I5, and a tamper-evident local ledger | Hypothesis property/mutation tests, real labelled held-out evaluation, calibration and late-detection pipeline test |
| D — Blockchain | `src/shrinkhala_blockchain/`; epoch checkpoints, compromise reports, re-authorization and confidence-tier policy | Python/Solidity parity, Anvil deployment, rollback edge cases, transaction/gas measurements |
| E — Audit | `src/shrinkhala_audit/`; append-only session timeline and storage adapters | Live Supabase migration/read/write verification and row-level access policy |
| Pipeline | `src/shrinkhala_pipeline/`; connects the components and runs the recovery loop | End-to-end late-detection, rollback, branch-preservation and no-payload-leakage checks |
| Frontend | `frontend/`; offline walkthrough, timeline and optional Supabase Live mode | Browser regression and test-project Live-mode verification |

## Known limitations

- The current detector is a pattern/normalization system. Its performance on unseen, paraphrased, translated, and domain-shifted inputs has not been established by a verified held-out evaluation.
- The handwritten payload experiment is a pipeline smoke test using mock agents and a stand-in chain. It is not a detector benchmark or a measure of real-model agent behaviour.
- No independent second-signal provider is wired into the integrated pipeline. The safe default is no slashing. The demo-only second signal is simulated and must not be described as independent evidence.
- The current Supabase browser-read policy grants broad anon access to audit rows, including the payload field. Use synthetic data only until access is restricted to the intended session/viewer.
- Anvil deployment and live Supabase execution require external services and have not been marked complete merely because their code or migrations exist.
- A confirmed injection at turn 0 has no earlier clean checkpoint. The pipeline currently fails loudly rather than silently treating genesis as a verified prior state; any genesis-recovery change requires a reviewed cross-component contract and tests.

## Evidence rules

- Separate unit tests, mocked pipeline tests, real-chain tests, live-service tests, and clean-environment tests in all reports.
- A test that is skipped is not a pass. An owner-reported local test result is not a substitute for a reproducible run from this checkout.
- Do not report detector precision, recall, F1, false-positive rate, calibration, or worst misses until a licensed/version-pinned held-out dataset has been evaluated.
- Keep synthetic, human-generated, curated, simulated, and repository-content sources clearly distinguished.
- Commit only dataset metadata, configuration, checksums, and aggregate metrics. Keep raw rows and exported prompt payloads outside Git.

## Review process

Use a work card for changes that affect cross-component contracts. Request review from the maintainers of the affected components, inspect the complete diff, and merge only after the relevant acceptance checks pass. A fresh-context review is useful for novelty and security claims but must not be represented as an independent test execution.
