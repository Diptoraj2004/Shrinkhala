# Shrinkhala

**Containment of prompt-injection contagion in multi-agent LLM workflows through detection, rollback, chain integrity, on-chain checkpoints and append-only audit.**

## Overview

Shrinkhala inspects each agent turn before it is forwarded. When Component C confirms an injection, the pipeline uses sender/recipient relationships to identify the affected history, truncates the chain to the last clean turn, resumes Component A from the preserved task and context, records the actions, and can apply a graded blockchain penalty only when an independent second signal is explicitly supplied.

## Architecture

```mermaid
flowchart LR
    A[A: Agent swarm] -->|AgentTurnEvent| P[Integration pipeline]
    P --> B[B: SHA-256 chain]
    P --> C[C: Detection and healing]
    P --> D[D: Blockchain checkpoints]
    P --> E[E: Audit trail]
    E --> S[(Supabase audit_trail)]
    S --> F[Frontend timeline]
```

| Part | Responsibility | Source |
|---|---|---|
| A | 3–6 agent orchestration, turn events, halt and resume | `src/shrinkhala_swarm/` |
| B | Hash chain, verification and truncation | `src/shrinkhala_gateway/`; additive pipeline gateway adapter in `chain.py` |
| C | Injection detection, forward tracing and healing directive | `src/shrinkhala_detection/` |
| D | Epoch-versioned checkpoints, compromise reports and slashing policy | `src/shrinkhala_blockchain/` |
| E | Append-only audit trail and Agent Card attestation | `src/shrinkhala_audit/` |
| Pipeline | Connects A–E and runs the recovery loop | `src/shrinkhala_pipeline/` |
| Frontend | Offline walkthrough and Supabase-backed timeline | `frontend/` |

## Integration state

This repository snapshot is an integration candidate, not a claim that every external service or live-chain step has been independently verified. Component A's existing GitHub implementation is preserved by the integration overlay. The overlay deliberately does not copy files into `src/shrinkhala_swarm/`, `src/shrinkhala_gateway/models.py`, `src/shrinkhala_gateway/service.py`, or the existing `src/shrinkhala_gateway/__init__.py`.

The following are separate verification gates before merging the integration pull request:

- Component C's real-dataset evaluation and scenario-2 late-detection test.
- Anvil deployment from the repository root using `py-solc-x`.
- Applying migrations to a real Supabase project and testing the live timeline.
- A teammate review of the flattened Component D contract/client changes.
- Bhumika's review of the additive gateway adapter.
- A clean-machine run of the entire test suite and demo.

Do not report the previous 74-Python-test target as passed until the complete suite passes in the current integration branch. Component A's owner reported 36/36 local tests, including a separate pytest 8.4.2 environment; that report is not a substitute for the integrated run.

## Install

Python 3.10 or newer is required. Create and activate a virtual environment, then install from the unified project metadata:

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
```

The compatible dependency ranges are in `pyproject.toml`. The Component A owner reported verification with LangGraph 1.2.22, Ollama 0.6.3, HTTPX 0.28.1, Pydantic 2.14.3, and pytest 8.4.2. The Solidity deployment path still requires a clean-machine check with the installed `py-solc-x` compiler.

## Test

```bash
python -m pytest -q
node frontend/test_audit.js
```

If a local Anvil node and `deployment.json` are not present, the Component D Anvil test is skipped with an explicit reason. Start Anvil and deploy the contract before expecting that test to run.

## Demo

Offline/in-memory demonstration:

```bash
python examples/demo_pipeline.py
```

The default is fail-closed for slashing: no independent second signal is supplied, so the demo does not apply a penalty. B’s INVALID status is not used as corroboration because B rejects that turn before C detection. To demonstrate the slash/re-authorize branch using an explicitly simulated signal:

```bash
python examples/demo_pipeline.py --demo-second-signal
```

The console output labels this signal as simulated. Do not describe it as independent corroboration or use it as evidence that the production two-signal requirement has been met. The demo prints which components are real and which are stand-ins and saves a JSON session sample.

Run the handwritten-payload pipeline experiment with:

```bash
python examples/pipeline_experiment.py
```

The recorded experiment is a pipeline smoke experiment using mock agents and handwritten payloads. It is not a real-dataset detector evaluation and must not be presented as one.

## Frontend

Open `frontend/index.html` directly in a browser for the offline session replay. The bundled `frontend/sample_session.js` is a historical walkthrough whose slash step used a simulated signal; its metadata labels that fact. Run the frontend logic test with `node frontend/test_audit.js`. Live Supabase mode requires the project URL and publishable/anon key. The demo saves a new `sample_session.json` for the JSON-file opener and leaves the tracked fixture untouched by default; use `--update-frontend-fixture` only when you deliberately want to replace it.

**Privacy warning:** the supplied migration grants the browser `anon` role read access to the audit table. `full_payload` contains raw event data. Use synthetic demonstration sessions only until row-level access is restricted to the intended viewer/session. Never put the service-role key in the browser or in Git.

## Supabase

Apply the three SQL migrations in filename order to a test project first. The third migration adds arrival-order `seq` and a browser read policy. It has not been independently executed against a live Postgres/Supabase project in this workspace. Backend writes use `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` (or the explicitly configured `SUPABASE_KEY` fallback). Keep secrets in environment variables or Colab Secrets.

## Blockchain

Component D targets Foundry Anvil on `127.0.0.1:8545`. From the repository root:

```bash
anvil
# in another terminal, after dependencies are installed:
python -m shrinkhala_blockchain.deploy
python -m shrinkhala_blockchain.self_test
```

Set `SHRINKHALA_DEPLOYMENT_FILE` when the deployment file is stored elsewhere. The first deployment may need an internet connection to install Solidity compiler 0.8.20. Do not commit `deployment.json`.

## Team ownership

| Owner | Area |
|---|---|
| Debatreya | A: Agent swarm |
| Bhumika | B: Gateway hash chain (review, validation and extensions; initial implementation by Dip) |
| Lisa | C: Detection and healing |
| Asitava | D: Blockchain |
| Dip | E: Audit, pipeline, frontend and integration |

See `docs/TEAM_CHECKLIST.md`, `INTEGRATION_STEPS.md` and `docs/PROJECT_STATE.md` for the current owner-by-owner work and acceptance criteria.
