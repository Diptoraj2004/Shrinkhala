# Shrinkhala technical acceptance checklist

This file tracks verifiable engineering conditions only. It intentionally excludes personal assignments, coordination messages, evaluation dates/times, and venue details.

Tick an item only when its acceptance condition has been demonstrated in the current branch.

## Repository and source integrity

- [ ] Work is isolated on the integration-fix branch; `main` is unchanged.
- [ ] Every changed file has been reviewed against its current content and callers.
- [ ] Existing Component A and Component B public source files are preserved unless a specific, reviewed interface change is required.
- [ ] Component C's direct API and package-level wrapper behaviour are documented and covered by tests.
- [ ] Duplicate or stale package trees cannot shadow the canonical import path.
- [ ] `git diff --check` passes; no secrets, deployment files, raw datasets, exported prompt payloads, or personal coordination details are staged.

## Components and pipeline

- [ ] Component A preserves the caller's original context and gives every later agent the complete prior-turn transcript.
- [ ] Component A resumes from clean kept events only and does not reuse pre-rollback model context.
- [ ] Clean-control tests confirm all agents contribute and later agents receive all earlier turns.
- [ ] Component B verifies the hash chain, rejects invalid transitions, and behaves correctly after truncation.
- [ ] Component C runs the complete self-test through pytest and includes property-based and mutation tests for I1–I5.
- [ ] Component C's labelled evaluation records source revisions, checksums, label maps, per-source and pooled precision/recall/F1/FPR/FNR, confusion counts and latency.
- [ ] Published-corpus exploratory results are not described as held-out benchmark results.
- [ ] Confidence calibration and threshold sensitivity are reported separately from classification accuracy.
- [ ] The late-detection scenario is tested through the integrated pipeline using real Component C, with the expected rollback and affected-turn trace.
- [ ] An unaffected parallel branch is retained; invalid and tainted records are excluded from the restored chain.
- [ ] Component D's Solidity contract and Python client agree on checkpoint epochs, rollback guards, slash conditions and re-authorization.
- [ ] Component E records ordered audit events without copying untrusted payload text into summaries.
- [ ] The frontend shows the same ordered session history and verifies the displayed hash chain.

## Dataset and evaluation integrity

- [ ] Each source has a pinned revision, checksum, licence/terms review, schema, label mapping and provenance class.
- [ ] Synthetic, human-generated, curated, simulated and repository-content datasets are not silently pooled.
- [ ] No model or threshold tuning is performed on the held-out test split.
- [ ] A text-only detector score is not presented as an action-level agent attack-success rate.
- [ ] Pipeline results distinguish mock agents, stand-in blockchain, real components and external services.
- [ ] Raw dataset records and derived payload lists stay outside Git unless redistribution rights are explicitly verified.

## External-service checks

- [ ] Anvil deployment is run from the repository root; the Solidity self-test and pytest integration test complete without being skipped.
- [ ] Gas and transaction counts are measured on a reproducible workload.
- [ ] Supabase migrations are applied to a disposable test project and insert/read/order behaviour is verified.
- [ ] Supabase access is restricted to the intended session/viewer before any private or real user record is used.
- [ ] Frontend offline and Live-mode tests complete using synthetic records.
- [ ] A fresh environment can install the project, run the test suite and execute the documented demo.

## Reporting and release readiness

- [ ] Test counts distinguish passed, failed and skipped tests.
- [ ] Results identify dataset version, split, provenance, label mapping and licence/terms status.
- [ ] Novelty claims remain unsupported until the stated comparison experiments and independent review are complete.
- [ ] No claim of independent corroboration is made for the simulated demo signal.
- [ ] The complete diff has been reviewed by maintainers of the affected components before merge.
