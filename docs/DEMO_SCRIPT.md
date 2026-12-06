# Demo script (10 minutes)

Evaluation: Thursday 10 Dec 2026, Lab-13, group 3, 10:40 to 10:50 AM. Software must run on our own laptop.

## Before the day (once, with internet)

1. Fresh clone, new virtual environment, `python -m pip install -e ".[test]"`, `python -m pytest -q`.
2. Install Foundry's `anvil`. Run `python -m shrinkhala_blockchain.deploy` once so the Solidity compiler is downloaded and cached.
3. Run the demo once with the chain, then once without it, so both paths are known.
4. Record a screen video of a full run. Put the repository, slides and video on a USB stick.

## Start-up on the laptop (2 minutes before the slot)

```
anvil                                              # terminal 1, leave it running
python -m shrinkhala_blockchain.deploy             # terminal 2
export SHRINKHALA_DEPLOYMENT_FILE=deployment.json  # Windows PowerShell: $env:SHRINKHALA_DEPLOYMENT_FILE="deployment.json"
```
Open `frontend/index.html` in the browser, already on the recorded session.

## Timing

| Time | Say or do |
|---|---|
| 0:00 | Problem: in a team of AI agents, one injected message can spread to every agent. |
| 1:00 | Architecture, one slide: A agents, B hash chain, C detector and healer, D blockchain, E audit trail, the pipeline between them, the contract that keeps them independent. |
| 2:30 | Run `python examples/demo_pipeline.py`. Read the first line aloud: which parts are real and which are stand-ins. Point at turn 2: injection confirmed and blocked before the next agent sees it, followed by rollback and resume. The safe default does **not** slash because no independent second signal is wired. Only when explicitly showing the teaching-only path, run `python examples/demo_pipeline.py --demo-second-signal` and state clearly that the signal is simulated, not independent evidence. |
| 4:30 | Switch to the frontend. Use the walkthrough from Start. Show the session path (T2 struck out, T2 re-run), then press "Verify chain in this browser", then "Tamper test" and show it turn red. |
| 6:30 | Results slide. `results/pipeline_experiment.md`: 27 of 33 handwritten attacks healed, every rollback correct, 0 false alarms on controls, and say which payloads were missed (paraphrase, translation). Say that the agents are mock and the payloads are not from a dataset. If `results/detection.md` exists, show it too. |
| 8:00 | Related work, one slide: PropGuard does trace and repair. Agent Flight Recorder does hash chains with on-chain anchoring. ERC-8004 does on-chain agent identity. We do not claim those. What we defend is the closed loop with checked safety, epoch checkpoints and graded penalties, and we say it is not yet measured. |
| 9:00 | Limits and next steps. Questions. |

## If something fails

1. Chain node fails: the demo falls back to a stand-in chain and says so. Say it aloud and continue.
2. Supabase fails: the demo uses the in-memory table. Say so.
3. Frontend fails: open `frontend/index.html` from the USB stick, or play the recorded video.
4. Never hide a fallback.

## Who does what

One person types, one person speaks, one person watches the time. Each member must be able to explain their own component line by line.
