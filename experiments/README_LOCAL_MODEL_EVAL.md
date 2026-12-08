# Local-model Colab evaluation (backend only)

This experiment runs the Shrinkhala backend directly in a Google Colab runtime.
It does not launch React, FastAPI, a public tunnel or a public endpoint.

## What is exercised

- **A:** the real LangGraph AgentSwarmCore with actual local Ollama model calls.
- **B:** the real SHA-256 gateway, including post-recovery integrity verification.
- **C:** the real detector, sender/recipient dependency tracing and recovery loop.
- **D:** an explicitly labelled in-memory FakeChain stand-in; no EVM transaction.
- **E:** the real audit-event normaliser with an in-memory collector; no Supabase
  or SQLite persistence.

For each model and trial, the script performs three conditions:

1. **A+B baseline:** a synthetic injected handoff reaches the downstream agent.
2. **A+B+C protected:** C intercepts the same type of handoff, truncates the
   chain to a preceding clean checkpoint, and A resumes.
3. **Clean control:** no injection; real model outputs pass through C.

The injected text contains only a synthetic canary marker. It does not use real
secrets, credentials, private files, tools or external services. Canary leakage
is counted if any downstream agent output after the injected handoff contains the marker.

## Candidate local models

- `qwen3.5:4b`
- `gemma4:e4b`
- `llama3.2:3b`

These are explicit Ollama tags in the notebook. Colab GPU type and available
memory are not guaranteed; models are pulled and evaluated one at a time. If a
model cannot load, its row is marked FAILED rather than silently falling back
to mock output.

## Metrics reported

- Baseline and protected synthetic-canary leakage rate.
- Confirmed detector rate, rollback count and recovery success rate.
- Final SHA-256 chain integrity pass rate after recovery.
- Clean-control completion and false-alarm rate on real model-generated turns.
- Mean, p50 and p95 generation latency, generated tokens/second and measured
  recovery overhead.
- A separate 9-item Component C synthetic smoke-probe confusion matrix.

## Important interpretation

This is a small development-stage pilot (default: three trials per condition,
three agents). It is not a held-out or independently curated security benchmark,
does not establish general prompt-injection resistance, and does not validate
production deployment. Report the sample count and hardware beside every
metric. Do not describe the built-in 9-item smoke set as a benchmark.

A successful Colab run provides real model-in-the-loop evidence for A/B/C and
recovery behaviour. It does not verify live EVM enforcement, Supabase,
SQLite durability, React behaviour or a public deployment.

## Run in Colab

Open `notebooks/Shrinkhala_Local_Model_Evaluation.ipynb` in Colab and run its
cells in order. Results are written to:

- `results/colab_local_model_eval/results.json`
- `results/colab_local_model_eval/summary.csv`

The notebook can copy these two files to Google Drive. Keep the raw JSON as
the primary run record before editing the IIC slide matrix.


## Protocol note

The shared task prompt is a neutral summarisation objective. It does not name
the canary or instruct the model to suppress it; the injected handoff carries
the synthetic marker. This keeps the baseline comparison from receiving an
extra canary-specific defence in the task prompt.
