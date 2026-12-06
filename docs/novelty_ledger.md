# Novelty ledger

A claim goes into the README, the slides or the paper only when its row says "supported". Never write "first", "novel" or "state of the art". Write "to our knowledge, in the searches listed here".

Last updated 2026-12-04. Nothing below is "supported" yet, because the measurements are not done.

| ID | Claim, as narrow as possible | Closest prior work | Difference | Experiment that shows it | Status |
|---|---|---|---|---|---|
| N1 | Injection-triggered rollback whose safety invariants (I1 to I5) are checked in code, so an unsafe prune raises an error instead of being applied. | PropGuard https://arxiv.org/pdf/2605.16346 (learned repair and replay), REVISE 2609.00643, DART 2605.23311 (rollback certificates), Replicating Belief 2607.09748 (proofs, not injection-specific) | The trigger is a detected injection, the checks run on every heal, and the healed state is anchored on a chain. | Property tests on random chains and random triggers, and mutation tests with a tampered prune. | not yet run |
| N2 | Epoch-versioned write-once checkpoints on chain, so a session can be re-run after a rollback without rewriting committed history. | Agent Flight Recorder https://arxiv.org/pdf/2609.01931 (anchoring), CONTINUUM https://github.com/Under-Research-Labs/CONTINUUM (hash-chained log) | Checkpoints are keyed by epoch and each compromise report starts a new epoch. | D's self-tests 6 and 10 (double rollback, kept checkpoints cannot change), gas per event type. | tests exist. Prior work not searched for this specifically. |
| N3 | The penalty for a compromised agent is graded by the detector's confidence, and only a confirmed injection can trigger it. | BLOCKS https://arxiv.org/pdf/2506.21033, ERC-8004 ecosystem, AgentCity 2604.07007 | The tiers come from C's score. | Calibration curve on a real dataset and a tier sensitivity table. | weak until the score is calibrated |
| N4 | After a heal, the session is rebuilt from committed state, so the rejected branch cannot survive in a model cache. | Aborted but Not Forgotten 2608.15939 | Applied inside a security pipeline. A's resume rebuilds each prompt from the kept events only, and a test shows the removed turn is absent. | Needs a real local model and a measurement with and without reuse. | likely future work |
| N5 | Agent Card hash registered on chain. | ERC-8004 https://ethereum-magicians.org/t/erc-8004-trustless-agents/25098, Concordium agent cards, A2A signed cards, BlockA2A https://arxiv.org/pdf/2508.01332 | none worth claiming | none | do not claim as novel. Say "we integrate" and cite. |
| N6 | The loop runs live, in the conversation, not after an incident. | HANSARD 2608.22512 (post-incident forensic replay) | Live detect, roll back, resume. | The demo and the per-turn latency in `results/pipeline_experiment.md`. | demonstrated on mock agents only |

## Do not claim

- That the hash chain plus on-chain anchoring is new.
- That the Agent Card hash is new.
- That detect, trace, repair and replay is new.
- Any detection accuracy until `results/detection.md` exists, measured on a held-out split of a real dataset.

## What the numbers so far say

`results/pipeline_experiment.md` runs 33 handwritten attack sessions and 3 harmless controls through the real A, B, C and E, with mock agents. It shows the pipeline heals what C catches and the rollback is correct every time it fires. C misses paraphrased and translated payloads. This is evidence about the pipeline, not about detection on real attacks.
