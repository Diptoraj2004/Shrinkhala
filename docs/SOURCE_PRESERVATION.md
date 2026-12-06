# Source preservation and intentional integration changes

Base checked: `main` at `cab0717f154cc0d471e088d84a8af899c1134d66` (6 Dec 2026). The guarded apply script stops if the base or protected blobs differ.

## Preserved from the current GitHub repository

The older user-created ZIP was reviewed selectively. It contains earlier copies of several components and documents; those copies are not used where the current GitHub implementation or the guarded overlay is newer. The repository remains the source of truth.



- All of `src/shrinkhala_swarm/`, including `core.py`, `models.py`, `__init__.py`, provider/registry files.
- All current A tests in `tests/test_swarm_core.py`.
- Current B public files: `src/shrinkhala_gateway/__init__.py`, `models.py`, `service.py`.
- Current C implementation: `src/shrinkhala_detection/component_c.py`.
- Current `config/agents.json`.
- Current historical Supabase migrations.

## Additive integration files

- B adapter: `src/shrinkhala_gateway/chain.py` and `integration_models.py`; no overwrite of B's existing public files.
- C package exports: `src/shrinkhala_detection/__init__.py`; `component_c.py` remains unchanged.
- A serialization contract test.
- Pipeline, frontend, examples, team documentation, result placeholders and new tests.

## Intentional replacements / relocations

- `pyproject.toml`, `.gitignore`, README and requirements are root/shared integration files and are replaced only after SHA verification.
- E audit service/models/tests are updated to arrival-order `seq`, session listing and truncation entries; old versions are backed up.
- D's mixed legacy tree is intentionally replaced by the flattened epoch-aware integration package after checking its entire Git tree SHA and backing it up outside the repository. Asitava must review this replacement before merge.
- The existing root `demo_injection.py` is moved byte-for-byte to `examples/demo_injection.py`.
- A third Supabase migration is added; the existing two migrations remain unchanged.

The integration branch is not the final merge approval. Every changed component folder requires its owner review, and all tests/demo gates must pass.
