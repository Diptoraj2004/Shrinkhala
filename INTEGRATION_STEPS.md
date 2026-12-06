# Integration steps — safe overlay for the current `main`

This procedure is written for the GitHub state checked on 5 December 2026. The script refuses a different base commit or modified protected files. If `main` advances before you apply the bundle, stop and reconcile the new changes instead of forcing the copy.

## 1. Start from a fresh current `main`

```bash
git clone https://github.com/Diptoraj2004/Shrinkhala.git
cd Shrinkhala
git fetch origin --prune
git switch main
git pull --ff-only origin main
git status --short
```

The working tree must be clean. Create the integration branch:

```bash
git switch -c integration/demo-ready
```

Do **not** merge `debatreya/swarm`, `component-c` or `asitava-blockchain` again: A/C/D and B are already merged by PRs #3–#6. PR #2 is still an old open A pull request; do not merge it again.

## 2. Upload and extract the bundle

### Google Colab

```python
from google.colab import files
uploaded = files.upload()  # choose Shrinkhala-integration-ready.zip
```

Then:

```bash
unzip -q Shrinkhala-integration-ready.zip -d /content/shrinkhala-bundle
python /content/shrinkhala-bundle/shrinkhala-integration-ready/apply_integration.py --repo /content/Shrinkhala --dry-run
# Only if the dry run passes:
python /content/shrinkhala-bundle/shrinkhala-integration-ready/apply_integration.py --repo /content/Shrinkhala
```

### Local terminal

Extract `Shrinkhala-integration-ready.zip` beside (not inside) the repository, then run:

```bash
python ../shrinkhala-integration-ready/apply_integration.py --repo . --dry-run
# Only if the dry run passes:
python ../shrinkhala-integration-ready/apply_integration.py --repo .
```

The script makes an external backup of replaced files and the old D folder. It preserves Component A's `src/shrinkhala_swarm/` and its tests; preserves B's existing `models.py`, `service.py` and `__init__.py`; preserves C's `component_c.py`; and adds only the C wrapper plus the class-based B integration adapter. It intentionally replaces the mixed legacy D package with the flattened D package from the bundle.

## 3. Inspect the result before committing

```bash
git status --short
git diff --check
git diff --stat
git diff -- .gitignore pyproject.toml README.md docs/INTERFACE_CONTRACT.md
```

Review the D folder replacement and audit updates. Confirm the following protected paths were not modified by the overlay:

```bash
git diff -- src/shrinkhala_swarm
# Expected: no diff

git diff -- src/shrinkhala_gateway/models.py src/shrinkhala_gateway/service.py src/shrinkhala_gateway/__init__.py
# Expected: no diff

git diff -- src/shrinkhala_detection/component_c.py
# Expected: no diff
```

The existing root `demo_injection.py` is moved to `examples/demo_injection.py`; Git should detect this as a rename when content is unchanged.

## 4. Install and test

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
python -m pytest -q
node frontend/test_audit.js
python examples/pipeline_experiment.py
python examples/demo_pipeline.py
# Optional: show a clearly labelled synthetic second-signal branch
python examples/demo_pipeline.py --demo-second-signal
# Optional only: update the tracked frontend walkthrough fixture after reviewing the output
python examples/demo_pipeline.py --update-frontend-fixture
```

The D Anvil test is skipped unless the configured `SHRINKHALA_RPC_URL` is reachable and the configured `SHRINKHALA_DEPLOYMENT_FILE` (default `deployment.json`) exists. To exercise D, in a separate terminal start `anvil`, then run `python -m shrinkhala_blockchain.deploy`, and rerun pytest.

Safe default: slashing does not occur without an independent second signal. To demonstrate the slash/re-authorize branch only, use `python examples/demo_pipeline.py --demo-second-signal`; the output labels it simulated. Do not present the synthetic signal as independent evidence.

## 5. Configure Supabase only after checking the migration policy

Apply the three SQL migrations in filename order to a test project. The third migration allows the `anon` role to read the audit table for the frontend. Since `full_payload` stores raw event data, use synthetic demo sessions only until session-level access control is implemented. Backend writes use `SUPABASE_SERVICE_ROLE_KEY` kept in Colab Secrets or environment variables; never put this key in frontend code or Git.

Verify that rows appear in `seq` order and that frontend Live mode can read the synthetic session using the publishable/anon key. Verify that writes from that key are denied.

## 6. Commit in logical groups

Do not stage the entire repository blindly. Review and commit one logical group at a time:

```bash
git add src/shrinkhala_blockchain
git add tests/test_blockchain_anvil.py tests/test_slashing_policy.py
git commit -m "Integrate flattened epoch-aware blockchain package"

git add src/shrinkhala_gateway/chain.py src/shrinkhala_gateway/integration_models.py
git add src/shrinkhala_pipeline tests/test_pipeline.py tests/test_integrated_gateway.py
 git commit -m "Add the A-to-E integration pipeline and gateway adapter"

git add src/shrinkhala_audit tests/test_audit_trail.py supabase/migrations
 git commit -m "Upgrade the audit trail to arrival-order session timelines"

git add src/shrinkhala_detection/__init__.py tests/test_swarm_result_contract.py
 git commit -m "Add component exports and verify the A result contract"

git add frontend examples results docs README.md INTEGRATION_STEPS.md pyproject.toml requirements.txt requirements-dev.txt .gitignore
 git commit -m "Add integration demo, frontend, contract and project documentation"
```

If a command reports a path was already committed in an earlier group, use `git status` and stage only the unstaged remainder. Do not create empty commits.

## 7. Push and open a draft pull request

```bash
git status --short
git push -u origin integration/demo-ready
```

Open a **draft** pull request from `integration/demo-ready` into `main`. Ask Debatreya to review A-related compatibility/tests, Bhumika to review the additive gateway adapter, Lisa to review the C wrapper/pipeline and provide dataset evidence, and Asitava to review the flattened D package/Solidity changes. Dip reviews shared files and the overall pipeline. Convert from draft only after acceptance checks pass.

## 8. Final demo-machine verification

On 9 Dec, clone the PR branch onto the actual demo laptop in a fresh folder, create a new venv, install, run tests, start Anvil, deploy, run the demo, open the frontend, and perform two timed rehearsals. Record a video and keep a USB backup. A stand-in must be labelled as a stand-in on screen and in speech.
