# Shrinkhala: team checklist (updated 5 December 2026)

Evaluation: Thursday 10 December, 10:40–10:50 AM, Lab-13. Keep the same target milestones for everyone, but complete tasks earlier whenever their dependencies are ready. Tick an item only when its acceptance condition is true. An integration file being prepared locally is not the same as being pushed, reviewed, tested or merged.

## Shared schedule

| Date | Shared target |
|---|---|
| Sat 5–Sun 6 Dec | Selective integration, owner reviews, real-dataset evaluation, scenario 2, Anvil deployment verification. |
| Mon 7 Dec | Frontend live-data test, results tables and novelty ledger. |
| Tue 8 Dec evening | Freeze and tag `v0.9-demo`; slides complete. |
| Wed 9 Dec | Fresh-machine run, two timed 10-minute rehearsals, video and backups. |
| Thu 10 Dec | Evaluation, Lab-13, 10:40–10:50. |

## Dip — integration, E, pipeline, frontend, git and presentation

- [ ] Create `integration/demo-ready` from the latest `origin/main`; do not re-merge A/B/C/D branches already merged by PRs #3–#6.
- [ ] Apply the integration overlay using `apply_integration.py`; confirm it preserves `src/shrinkhala_swarm/` and existing B/C source files except the explicitly additive adapter and C package wrapper.
- [ ] Review every staged change with `git status --short`, `git diff --stat`, `git diff --check` and file-level diffs. Do not push a blind ZIP copy.
- [ ] Share the draft PR and request Debatreya, Bhumika, Lisa and Asitava reviews on their affected files.
- [ ] Run all Python tests, frontend tests, pipeline experiment and demo; record actual pass/skip/fail counts.
- [ ] Run scenario 2 with Lisa's real C: five turns exist, the detector misses turn 2, rollback is 1, affected turns are `[2, 3, 4]`.
- [ ] Apply the three Supabase migrations in order to a test project; verify insert and `seq` order. Do not use sensitive records with the current broad anon read policy.
- [ ] Test frontend Live mode using the publishable key; verify select works for synthetic demo data and writes are refused.
- [ ] Fill `results/detection.md` only after Lisa supplies dataset, exact test split, licence and measured outputs. Re-run `examples/pipeline_experiment.py --payloads ...` with the agreed payload source.
- [ ] Fill novelty ledger status honestly; every slide claim must have a supported row or be removed.
- [ ] Send a short project-status update to Dr. Arpita Dutta if required by the evaluation notice.
- [ ] Finish eight slides following `docs/DEMO_SCRIPT.md`; obtain a fresh-context Goldfish review (type 4) with no open finding.
- [ ] Freeze on 8 Dec evening; tag `v0.9-demo` only after reviews and tests.
- [ ] On 9 Dec: fresh clone, new venv, install, tests, Anvil deploy, demo, two timed rehearsals, save video and USB backup.
- [ ] Prepare viva explanations for `pipeline.py`, `audit/service.py`, and the integration adapter.

## Debatreya — Component A: Agent Swarm Core

**Already present in current `main` (verified from source):** original task/context retained across resume; unknown session raises `ValueError`; context is deep-copied; recipient validation is applied to kept events; injection is tracked per session and can be configured as persistent; `SwarmRunResult` is a Pydantic model with `halted_at_turn=None` for a clean run. Owner-reported local status: 36/36 tests, including pytest 8.4.2.

- [ ] Review/confirm the Pydantic result contract: callers use attributes; dictionary/JSON callers use `result.model_dump(mode="json")`; serialized `halted_at_turn` is always present (`None` on clean runs).
- [ ] Move `demo_injection.py` from repository root into `examples/` (the integration script performs a hash-checked move); confirm no root copy remains.
- [ ] Coordinate with Lisa and provide ten benchmark payloads from the agreed labelled test split, with source URL, version, licence and exact split filename.
- [ ] Review the first-turn (turn 0) rollback limitation with Lisa/B/D; do not mark automatic genesis recovery as implemented until the cross-component contract and tests exist.
- [ ] Identify which selected payloads the current detector actually catches; give score/evidence for the live-demo subset. Keep the full evaluation set separate from the demo subset.
- [ ] Confirm the dependency versions and public signatures already shared; flag any mismatch found during integration rather than editing shared root files directly.
- [ ] Run A tests after the integration branch is created and help debug any cross-component failure involving `resume`, event fields or pipeline halt behavior.
- [ ] Optional only: one real-model agent with a mock fallback; demo must remain reliable without network/model access.
- [ ] Prepare a line-by-line viva explanation of `core.py`, injection tracking and context reconstruction.

## Bhumika — Component B: gateway hash chain

- [ ] Review current B files on `main` and the additive integration `src/shrinkhala_gateway/chain.py` plus `integration_models.py`.
- [ ] Confirm hash coverage, GENESIS, turn-order checks, invalid-turn rejection, snapshot immutability, verification after tampering, truncation and resumed chaining.
- [ ] Confirm how the additive adapter coexists with the existing B `service.py` and public package exports; no existing B file should be silently replaced.
- [ ] Review `tests/test_integrated_gateway.py`; done when tests pass and she approves the adapter contract.
- [ ] Explain the ten hash-chain viva questions in the original checklist. Merkle Mountain Range work remains optional.

## Lisa — Component C: detection and healing

- [ ] Confirm dataset choice (BIPIA, InjecAgent or another suitable source), URL, licence, version/commit, exact test split filename and row counts.
- [ ] Agree ten payloads with Debatreya. Provide labels and identify verified detector hits for the live demo.
- [ ] Change `decide_healing` to return only `HealingDirective`, or explicitly approve the temporary `shrinkhala_detection` wrapper; remove the wrapper only after the direct API is compatible.
- [ ] Convert self-tests into pytest tests under `tests/`.
- [ ] Run real-dataset evaluation on test split only; include precision, recall, F1, false-positive rate, confusion matrix, latency and ten worst misses for each dataset.
- [ ] Report baseline comparisons and adaptive/paraphrase/translation degradation. Do not tune on the test split.
- [ ] Verify scenario 2: five turns, detector miss at turn 2, rollback to 1, affected `[2, 3, 4]`.
- [ ] Keep the turn-0 limitation explicit: Lisa/C and the A/B/D owners must agree on a genesis rollback representation before automatic recovery is claimed; current pipeline rejects an unsafe rollback target.
- [ ] Run I1–I5 property tests with at least 200 generated cases; test tampered prunes.
- [ ] Coordinate calibrated confidence with Asitava before any claim about slashing tiers.
- [ ] Add the one-page related-work comparison and cite DART/REVISE in the novelty ledger; do not overclaim novelty.
- [ ] Prepare line-by-line viva explanations.

## Asitava — Component D: blockchain

- [ ] Review the integration's flattened D package and Solidity checkpoint guard V21-03; approve or request changes while retaining the regression test.
- [ ] Confirm all paths and imports work from the repository root; the legacy nested package and numbered scripts are removed only on the integration branch after backup.
- [ ] Resolve `CHANGES.md`/README references; the integration overlay supplies `CHANGES.md`.
- [ ] Run `python -m shrinkhala_blockchain.deploy` against Anvil using `py-solc-x` and confirm the exact README commands.
- [ ] Run all ten D self-tests on Anvil; confirm pytest skips cleanly when no node/deployment is present.
- [ ] Decide which laptop starts Anvil on demo day and record exact Windows PowerShell commands.
- [ ] Extend slash/reauthorize records with session/related-turn metadata if the contract calls for it.
- [ ] Define and justify an actual independent second signal. Until then, slashing is fail-closed; the demo-only simulated signal is not independent evidence.
- [ ] After Lisa's calibration, justify slash tiers with a table and tests.
- [ ] Measure gas and transaction counts over 20 real-chain sessions; record gas per event type.
- [ ] Prepare contract/client viva explanation.

## Shared data, novelty and presentation

- [ ] Dataset and split names, source, licence and row counts are recorded before scoring.
- [ ] No detector tuning on the test split; report weak results and label limitations.
- [ ] The novelty ledger exists; only supported rows appear in slides/README. Do not claim Agent Card hashes or hash-chain-plus-chain-anchor as new.
- [ ] Eight slides follow `docs/DEMO_SCRIPT.md`; every demo line states real components versus stand-ins.
- [ ] Two timed 10-minute rehearsals on 9 Dec; every member explains their own code without opening it.
- [ ] Uniform, laptop, charger, adapter, hotspot, printed slides, USB backup and demo video ready.

## Git and safety gates

- [ ] No force-push to `main`; no keys, `.env`, `deployment.json`, `.pyc` or private dataset rows in Git.
- [ ] Each teammate reviews changes touching their component folder.
- [ ] Shared files (`README.md`, `pyproject.toml`, `requirements*.txt`, contract) are coordinated through Dip's integration PR.
- [ ] The PR is not merged until tests and demo pass on the integration branch and required owners approve.
- [ ] Do not delete the stale `feature/agent-swarm-core` branch or close PR #2 until its relationship to merged PR #3 has been reconciled.
