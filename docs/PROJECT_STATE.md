# Shrinkhala project state

Last checked: 5 December 2026. Repository evidence was read from GitHub during preparation of this integration bundle. If the repository changes before applying the bundle, the apply script refuses a mismatched base rather than overwriting newer code.

## Evaluation

Thursday 10 December 2026, Lab-13, 10:40–10:50 AM. The team target milestones remain: integration and real-data evaluation by 6 Dec; frontend/live data and results by 7 Dec; freeze/tag v0.9-demo by 8 Dec evening; clean-machine test and two timed runs on 9 Dec; evaluation on 10 Dec. Finish earlier where possible without bypassing tests/reviews.

## GitHub state observed

Repository: https://github.com/Diptoraj2004/Shrinkhala

- Default branch: `main`
- `main` head at last check: `cab0717f154cc0d471e088d84a8af899c1134d66`
- Branches visible: `main`, `component-c`, `debatreya/swarm`, `feature/agent-swarm-core`.
- PR #3 (A), #4 (C), #5 (D), and #6 (B) are merged into `main`.
- PR #2 from `feature/agent-swarm-core` remains open and unmerged; do not merge it again or close it until its relationship to PR #3 is reviewed.
- `integration/demo-ready` did not exist at the time of this check.

## Components

| Area | Repository state / integration notes | Still to verify |
|---|---|---|
| A | Current GitHub `main` contains Pydantic `SwarmRunResult`, task/context preservation, unknown-session rejection, recipient validation and per-session injection tracking. Component A owner reported 36/36 tests, including pytest 8.4.2. | Run full integrated suite; move root `demo_injection.py` to `examples/`; agree benchmark payloads with Lisa. |
| B | Current `main` contains the original gateway service/models. The integration bundle adds an isolated class-based `chain.py` adapter without replacing B's existing `models.py`, `service.py` or package exports. | Bhumika review; verify contract behavior and adapter tests. |
| C | Current `main` contains `component_c.py`; its `decide_healing` currently returns a tuple. The integration bundle adds a package wrapper returning only the directive. | Lisa to align the owned public function or approve the wrapper; pytest tests; real dataset evaluation; scenario 2. |
| D | `main` contains the older mixed flat/nested blockchain layout. The bundle deliberately replaces the D package with the flattened, epoch-aware files from the integration package and removes nested/numbered legacy copies on the integration branch only. | Asitava review; run deploy.py on Anvil; test 10; gas table; Windows startup. |
| E | `main` contains the initial audit service. The bundle upgrades E for arrival-order `seq`, `after_seq`, session list and chain truncation events. | Run unit tests and real Supabase migrations/insert/read path. |
| Pipeline | Not in the observed `main` tree. | Run full integration scenarios, correct rollback and no payload leakage. |
| Frontend | Not in the observed `main` tree. | Offline logic test and live Supabase demo. |

## Known open issues / limitations

- The current integration package's real-dataset evaluation is not complete. Handwritten payload experiment results are pipeline smoke-test results, not detector metrics.
- C's regex detector is known to miss paraphrased and translated payloads; report this.
- Slashing previously used a hard-coded `second_signal=True`. The integration bundle changes this to fail-closed behavior: no slash without an explicitly supplied independent-signal provider. A synthetic demo flag is labelled as simulated only.
- The frontend read policy allows the anon role to select all audit rows. Use synthetic data only until session-level access control is implemented.
- SQL migrations have not yet been confirmed against a real Supabase project.
- `py-solc-x` deployment has not been independently run from the repository root after flattening.
- The complete integration test suite and clean-machine demo have not yet been independently verified.
- A confirmed injection at turn 0 has no earlier clean checkpoint. The pipeline fails loudly rather than treating turn 0 as safe; automatic genesis rollback needs a jointly reviewed B/C/D contract change (O-10).

## EGM workflow

Use a work card for integration/schema changes. For the contract change, prepare a Goldfish review packet and ask a fresh chat with no project history to review it. This current chat is not an independent Goldfish review. Merge only after resolving review findings and confirming acceptance tests.
