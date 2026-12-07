# Shrinkhala quick start

This repository is the source of truth. The old ZIP-overlay workflow and its apply_integration.py script are not part of the current checkout; do not follow instructions that require them.

## One-command local demonstration

Python 3.10+ is required. The launcher creates/reuses an isolated virtual environment, installs the Python API dependencies, downloads a compatible Node.js LTS runtime if necessary, builds React, runs the Python and frontend checks, initialises SQLite, starts FastAPI and prints the browser URL.

From a terminal on Linux/macOS:

~~~bash
curl -fsSL https://raw.githubusercontent.com/Diptoraj2004/Shrinkhala/feature/colab-launcher-sqlite/start.py | python -
~~~

From PowerShell:

~~~powershell
(Invoke-WebRequest -UseBasicParsing 'https://raw.githubusercontent.com/Diptoraj2004/Shrinkhala/feature/colab-launcher-sqlite/start.py').Content | py -
~~~

The launcher clones this review branch into a Shrinkhala folder in the current directory. It does not overwrite an existing folder. On later runs, enter the cloned folder and use:

~~~bash
python start.py
~~~

The application binds to 127.0.0.1 only. The printed URL is for the same computer; it is not a public hosted link. Stop the server with Ctrl+C. Local sessions persist in data/shrinkhala.sqlite3.

## Google Colab verification

Colab is used to build the frontend, install dependencies, execute tests and preserve the SQLite test database/report in Google Drive. It does not start a public web service or attempt to keep the runtime alive. Colab runtimes can be terminated by Google.

In a Colab notebook:

~~~python
!git clone --depth 1 --branch feature/colab-launcher-sqlite https://github.com/Diptoraj2004/Shrinkhala.git
%cd /content/Shrinkhala
!python start.py --mode colab
~~~

The launcher asks to mount Google Drive and stores the SQLite file and run log under MyDrive/Shrinkhala/. If Drive cannot be mounted, it reports that it is using temporary runtime storage.

A ready-to-open notebook is at notebooks/Shrinkhala_Colab_Verification.ipynb.

## What the local demo proves

- A–C use the existing orchestration, gateway and detector/healing implementation.
- Demo agents produce deterministic outputs; they are not live LLM agents.
- D uses an in-memory stand-in in the controlled API demo; no EVM transaction is sent.
- No independent second signal is supplied, so slashing remains fail-closed.
- SQLite stores local session/event display data across application restarts. Component B remains responsible for hash-chain integrity; SQLite itself is not a tamper-proof ledger.
- The historical walkthrough is a separate recorded fixture and labels its simulated slashing signal.

Do not present a mock agent, stand-in blockchain event or simulated second signal as a live external service result.

## Test manually

~~~bash
python -m pytest -q
node frontend/test_audit.js
~~~

If a local Anvil node and deployment file are not present, the Component D Anvil test is skipped with an explicit reason. A skipped external-service test is not a pass.

## Storage and Supabase

The standalone API uses SQLite by default. Set SHRINKHALA_DB_PATH to change its location. Supabase integration remains a separately configured remote capability; local SQLite persistence does not imply that Supabase synchronisation is implemented.

Never place a Supabase service-role key in React, a public repository or a browser environment. Backend secrets belong in environment variables or managed secrets.

## Research and evaluation boundaries

The current detector is a pattern/normalisation system. Its performance on unseen, paraphrased, translated and domain-shifted inputs has not been established by a verified held-out evaluation.

The handwritten payload experiment is a pipeline smoke test with mock agents and a stand-in chain. It is not a detector benchmark or a measure of real-model agent behaviour.

No independent second-signal provider is wired into the integrated pipeline. The safe default is no slashing. The demo-only signal is simulated evidence, not independent corroboration.

Keep unit tests, mocked pipeline tests, live-service tests, real-chain tests and clean-machine tests distinct in reports. Do not claim a skipped or unexecuted external-service check as passed.
