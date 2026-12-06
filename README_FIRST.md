# Shrinkhala quick start

This repository is the source of truth. The old ZIP-overlay workflow and its `apply_integration.py` script are not part of the current checkout; do not follow instructions that require them.

The integration-fix branch was created from `main` at commit `c0a48f6ef81a205928c612614932539598dc4460`. Review all branch changes before opening or merging a pull request.

## Set up

Python 3.10 or newer is required.

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
```

## Verify the local checkout

```bash
python -m pytest -q
node frontend/test_audit.js
python examples/demo_pipeline.py
python examples/pipeline_experiment.py
```

The pipeline experiment uses mock agents, a stand-in blockchain and handwritten default inputs. It is a smoke experiment, not a real-dataset detector benchmark.

## Run a labelled detector evaluation

Use only a confirmed, licensed, version-pinned dataset file and its exact held-out split. Never tune against that split. Keep the raw file and generated payload exports outside Git.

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
  --id-field "id" \
  --report results/detection.md
```

The current evaluator accepts CSV, JSON and JSONL. For a pipeline smoke run, export a small deterministic sample of positives to a local JSON file and pass both `--payloads` and a source description to `examples/pipeline_experiment.py`.

See [the dataset plan](eval/DATASET_PLAN.md), [the evaluation guide](eval/README.md), and [the technical acceptance checklist](docs/TEAM_CHECKLIST.md).

## External services and safety

- The default demo uses in-memory audit storage and a stand-in blockchain when external services are not configured.
- Anvil deployment requires a running local node and a deployment file. Do not commit `deployment.json`.
- The current Supabase browser-read migration exposes audit rows to the anon role. Use synthetic sessions only until access is scoped to the intended session/viewer.
- Never commit API keys, service-role keys, `.env` files, raw benchmark rows, or exported prompt payloads.
- Slashing must remain fail-closed unless a real independent second-signal provider is implemented and reviewed. The demo-only signal is simulated evidence, not independent corroboration.

No full-suite, live-Supabase, deployed-chain, or real-dataset result should be described as passed until it has actually been run and its output reviewed.
