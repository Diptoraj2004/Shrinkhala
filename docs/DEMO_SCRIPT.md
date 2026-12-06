# Technical demo runbook (10-minute sequence)

This file documents the reproducible software walkthrough only. It excludes evaluation dates, times, venues, travel arrangements and personal presentation assignments.

## Prerequisites

1. Use a clean checkout and virtual environment; install with `python -m pip install -e ".[test]"` and run `python -m pytest -q`.
2. Install Foundry Anvil if the blockchain path is being tested. From the repository root, run `python -m shrinkhala_blockchain.deploy` after starting the local node.
3. Run the demo with and without the local chain so both the real-chain and stand-in paths are understood.
4. Confirm the frontend offline walkthrough opens from `frontend/index.html`.

## Start local services

```bash
anvil
```

In another terminal:

```bash
python -m shrinkhala_blockchain.deploy
```

Set the deployment-file variable only if the file is stored outside the default location:

```powershell
$env:SHRINKHALA_DEPLOYMENT_FILE="deployment.json"
```

Open `frontend/index.html` and select the recorded synthetic walkthrough or a newly generated synthetic session.

## Walkthrough sequence

| Elapsed time | Demonstration |
|---|---|
| 0:00 | Explain the problem: an injected message in a multi-agent workflow can contaminate later agent turns. |
| 1:00 | Show the architecture: A agent swarm, B hash chain, C detector/healer, D blockchain, E audit trail, and the integration pipeline. |
| 2:30 | Run `python examples/demo_pipeline.py`. Identify which components are real and which are stand-ins. Show detection, rollback and resume. The safe default does not slash because no independent second signal is wired. The optional `--demo-second-signal` flag is simulated and must be described as such. |
| 4:30 | Open the frontend walkthrough. Show the session path, use “Verify chain in this browser”, then run the tamper test. |
| 6:30 | Show `results/pipeline_experiment.md`. State that the experiment uses handwritten payloads, mock agents and a stand-in chain. Report misses as limitations; do not present this as a real-dataset detector evaluation. Show `results/detection.md` only after it contains a verified held-out evaluation. |
| 8:00 | Discuss related work and the narrow contribution claims in `docs/novelty_ledger.md`. Clearly identify unsupported claims and unmeasured work. |
| 9:00 | Explain current limitations and answer questions. |

## Failure handling

- If Anvil is unavailable, the demo may use a labelled stand-in chain. State that the on-chain path was not exercised.
- If Supabase is unavailable, the demo may use in-memory audit storage. State that live storage was not exercised.
- If the frontend is unavailable, report that verification step as not completed. Do not imply a live or recorded UI check passed when it did not.
- Never hide a fallback or claim a skipped external-service test as passed.

## Reproducibility

Use synthetic records and fake credentials only. Do not expose raw benchmark prompts, user data, service-role keys, local deployment keys or private coordination details during the walkthrough.
