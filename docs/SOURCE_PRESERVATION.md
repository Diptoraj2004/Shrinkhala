# Source preservation and integration boundaries

The integration-fix branch started from `main` at commit `c0a48f6ef81a205928c612614932539598dc4460`. The Git repository is the source of truth. Earlier ZIP/overlay instructions are historical and are not a required or supported application step.

## Protected component sources

The following existing source areas are treated as protected interfaces during integration fixes:

- Component A: `src/shrinkhala_swarm/` and its existing tests.
- Component B: `src/shrinkhala_gateway/__init__.py`, `models.py`, and `service.py`.
- Component C: `src/shrinkhala_detection/component_c.py`; any direct API change requires an interface decision and tests.
- Component D: the canonical package under `src/shrinkhala_blockchain/`; duplicate nested legacy copies should not be importable.
- Existing Supabase migration history; add corrective migrations rather than rewriting applied migrations.

## Additive integration surfaces

- B's pipeline adapter lives in `src/shrinkhala_gateway/chain.py` and `integration_models.py`.
- C's package-level export is in `src/shrinkhala_detection/__init__.py`. It currently adapts the tuple returned by `component_c.decide_healing` to the directive-only package contract.
- The cross-component recovery loop lives in `src/shrinkhala_pipeline/`.
- The append-only audit service lives in `src/shrinkhala_audit/`.
- Frontend and reproducible demo scripts live under `frontend/` and `examples/`.

## Change-control rules

- Do not replace A/B/C source files as part of a broad overlay or copy operation.
- Do not change a public return type without updating its contract, callers, and tests together.
- Before removing a legacy package path, confirm the canonical package imports and tests, then delete only the duplicate path.
- Do not silently overwrite Solidity or deployment logic; preserve the related tests and review the source/client contract together.
- Keep credentials, deployment files, private data, raw benchmark rows, and generated prompt payloads outside Git.

The current branch remains a review candidate until the changed-file diff, unit/property tests, integrated pipeline tests, and applicable external-service checks have been examined.
