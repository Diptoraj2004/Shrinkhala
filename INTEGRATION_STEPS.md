# Integration and verification guide

This guide describes the repository as it exists on the integration-fix branch. The branch began at `main` commit `c0a48f6ef81a205928c612614932539598dc4460`. The older guarded ZIP overlay, its base-commit check, and `apply_integration.py` are not part of this workflow.

## 1. Work in an isolated branch

```bash
git fetch origin --prune
git switch dip/integration-audit-fixes
git status --short
git log -1 --oneline
```

Do not make integration fixes directly on `main`. Before each change, inspect the current file and its callers. Avoid replacing a component's public files or changing a public return type without agreement from the relevant maintainer.

## 2. Install and run the local checks

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
python -m pytest -q
node frontend/test_audit.js
python examples/demo_pipeline.py
python examples/pipeline_experiment.py
```

Record actual pass, fail, and skip counts. A skipped Anvil test is not evidence that the contract was deployed or tested.

## 3. Review source boundaries

- Preserve the existing Component A swarm implementation and its tests unless an A-specific defect is isolated and reviewed.
- Preserve Component B's existing public models, service, and package exports. Add integration adapters rather than silently replacing those files.
- Preserve Component C's core implementation unless the change is directly scoped to C and its tests. The package wrapper currently normalizes the package-level `decide_healing` return value; do not change the direct component API without an explicit interface decision.
- Review Component D changes against both its Python client and Solidity contract. Do not keep duplicate legacy package trees that can be imported accidentally.
- Keep audit records free of raw untrusted text where possible; never add a public read path for private payloads.

## 4. Component C evaluation

Use a dataset only after its source, exact revision, licence/terms, row schema, label mapping, provenance, and held-out split have been checked. Run the labelled test split once; do not tune against it.

```bash
python eval/run_detection_eval.py \
  --input /path/to/heldout-test.jsonl \
  --dataset-name "DATASET_NAME" \
  --dataset-version "VERSION_OR_COMMIT" \
  --split "test" \
  --license "LICENSE" \
  --text-field "text" \
  --label-field "label" \
  --positive-label "1" \
  --id-field "id"
```

The primary operational metric counts only `CONFIRMED_INJECTION`, because that status triggers healing. Report `FLAGGED`-inclusive sensitivity separately. Keep synthetic, human-generated, curated, and repository-content datasets in separate result groups. Do not commit raw data or exported payload lists.

## 5. Pipeline and rollback gates

- Verify the real Component C late-detection scenario through the integrated pipeline, not only through a helper function.
- Confirm rollback is to the last supported clean checkpoint and that the affected-turn set matches the trace.
- Confirm unaffected branches survive, invalid records do not survive pruning, and a mutation that reintroduces a tainted record is rejected.
- Verify the audit trail contains ordered events but does not echo the untrusted payload.
- Keep the second-signal provider absent/fail-closed until an independent source is implemented and reviewed. A simulated demo flag is never independent corroboration.

## 6. External integration gates

### Anvil

Start Anvil locally, deploy from the repository root, and run the Component D self-test and pytest integration test. Capture transaction counts and gas per event type over a repeatable workload. Do not commit deployment artifacts or private keys.

### Supabase

Apply migrations to a disposable test project. The current anon read policy exposes audit rows broadly, including the payload field. Use synthetic records only until session-level access control is implemented and tested. Keep the service-role key server-side.

### Frontend

Run the offline logic test and inspect the timeline in a browser. For Live mode, use a test project and synthetic session data; verify unauthorized reads/writes are denied.

## 7. Pull-request acceptance

Before requesting merge:

```bash
git diff --check
git status --short
git diff --stat
python -m pytest -q
node frontend/test_audit.js
```

Review every changed file, check for secrets and raw datasets, and obtain review from the maintainers of the affected components. A pull request is not release-ready until the relevant automated checks and external-service gates have passed.

## 8. Reproducibility and privacy

Commit technical metadata only: source identifier, pinned version/commit, licence or terms status, checksum, schema, split, label mapping, provenance, evaluation configuration, and aggregate results. Keep source payloads, exported test strings, credentials, personal coordination details, schedules, and venue information outside the repository.
