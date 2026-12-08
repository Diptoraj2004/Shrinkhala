# Shrinkhala

**Containment of prompt-injection contagion in multi-agent LLM workflows through detection, rollback, chain integrity, on-chain checkpoints and append-only audit.**

## One-command demonstration

Python 3.10+ is required. The cross-platform launcher creates or reuses a virtual environment, installs the project/API dependencies, prepares a compatible Node.js runtime if one is not available, builds the React dashboard, runs automated checks, initialises SQLite and starts FastAPI. It prints the application URL only after the API and dashboard are ready.

Linux/macOS:

~~~bash
curl -fsSL https://raw.githubusercontent.com/Diptoraj2004/Shrinkhala/feature/colab-launcher-sqlite/start.py | python -
~~~

Windows PowerShell:

~~~powershell
(Invoke-WebRequest -UseBasicParsing 'https://raw.githubusercontent.com/Diptoraj2004/Shrinkhala/feature/colab-launcher-sqlite/start.py').Content | py -
~~~

The bootstrap command clones this review branch into a Shrinkhala subfolder in the current directory and does not overwrite an existing folder. After cloning, run python start.py from the repository directory. The server binds to 127.0.0.1 and is intended for a demonstration on the same computer, not public deployment.

See README_FIRST.md for Google Colab verification instructions, storage details and demo limitations.

## Architecture

| Part | Responsibility | Source |
|---|---|---|
| A | Agent orchestration, turn events, halt and resume | src/shrinkhala_swarm/ |
| B | SHA-256 hash chain, verification and truncation | src/shrinkhala_gateway/ |
| C | Injection detection, forward tracing and healing directive | src/shrinkhala_detection/ |
| D | Checkpoints, compromise reporting, re-authorisation and policy | src/shrinkhala_blockchain/ |
| E | Append-only audit event model and storage | src/shrinkhala_audit/ |
| API | Local FastAPI gateway and controlled demo | src/shrinkhala_api/ |
| Persistence | SQLite session and event store | src/shrinkhala_api/storage.py |
| Frontend | React/Vite security dashboard | frontend-react/ |



## Agent discussion context

The swarm runs agents sequentially. Agent 1 makes the initial contribution; each later agent receives explicitly approved `shared_context` fields and the complete ordered transcript of all earlier turns; arbitrary top-level caller context stays private to the orchestrator, then is prompted to review/extend or synthesize the discussion. After recovery, A rebuilds that transcript from clean kept events only. This is a shared sequential discussion, not a parallel full-mesh network.

The gateway's recipient field still records the next scheduled agent in the linear handoff. It is not a list of all agents that can later read the shared transcript. See docs/INTERFACE_CONTRACT.md for the visibility and provenance contract.

## Storage

The standalone API uses SQLite as its local persistent session store. By default, it creates data/shrinkhala.sqlite3; override the location with SHRINKHALA_DB_PATH.

SQLite stores session metadata, event payloads and verification summaries for the dashboard. It is not a tamper-proof ledger and does not replace Component B cryptographic hash verification.

Supabase remains an optional remote integration. The current launcher does not claim to synchronise SQLite to Supabase. Keep service-role credentials server-side only.

## Demo truthfulness

- The controlled API scenario uses deterministic demonstration agents, not live LLM inference.
- The controlled API blockchain component is an in-memory stand-in; it does not submit an EVM transaction.
- No independent second signal is supplied, so slashing remains fail-closed.
- The historical walkthrough fixture is a separate recording and explicitly marks its simulated slashing signal.
- The pattern-based detector has not yet been established on a verified held-out evaluation dataset.

## Tests

~~~bash
python -m pytest -q
node frontend/test_audit.js
~~~

The CI workflow builds the React static output before running API tests so that the root route is checked against the real dashboard build. The Anvil-dependent test is skipped when no local EVM node/deployment file is configured; that skip is not an external-chain pass.

## Supabase security

The fourth migration removes broad anon and authenticated table read access. Browser-side direct Live access remains disabled until a session-authorized backend endpoint is implemented and tested. Apply migrations to a disposable Supabase project first; this repository has not independently verified them against the user's hosted project. Never expose SUPABASE_SERVICE_ROLE_KEY to the frontend.

## Blockchain

Component D targets Foundry Anvil on 127.0.0.1:8545. From the repository root:

~~~bash
anvil
# In another terminal, after dependencies are installed:
python -m shrinkhala_blockchain.deploy
python -m shrinkhala_blockchain.self_test
~~~

Set SHRINKHALA_DEPLOYMENT_FILE when the deployment file is stored elsewhere. Do not commit deployment.json.

## Evaluation boundary

The handwritten payload experiment is a pipeline smoke test using mock agents and a stand-in chain. It is not a detector benchmark or proof of performance against unseen attacks. Report unit tests, mocked integration tests, live-service tests and real-chain tests separately.
