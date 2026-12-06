# Goldfish review packet — Shrinkhala integration overlay

Paste this into a brand-new chat with no prior Shrinkhala context. Attach only the listed files from the proposed integration branch.

## Files to inspect

- `docs/INTERFACE_CONTRACT.md` Sections 1–6 and open question O-5.
- `src/shrinkhala_gateway/chain.py` and `src/shrinkhala_gateway/integration_models.py`.
- `src/shrinkhala_detection/__init__.py` and the unchanged `component_c.py` signature.
- `src/shrinkhala_pipeline/pipeline.py`.
- `src/shrinkhala_blockchain/contracts/ShrinkhalaRegistry.sol`, `slashing_policy.py`, and `blockchain_client.py`.
- `tests/test_integrated_gateway.py`, `tests/test_pipeline.py`, `tests/test_slashing_policy.py`, and `tests/test_blockchain_anvil.py`.
- `INTEGRATION_STEPS.md`.

## Review questions

Does the additive B adapter match the contract? Can callers mutate the internal chain through returned objects? Does a confirmed C detection produce a deterministic, safe rollback and resume? Does the pipeline fail closed when independent corroboration is absent or invalid? Are slash and re-authorization claims consistent with the code? Does the D replacement preserve the checkpoint/epoch invariants? Can a clean checkout follow the integration instructions without overwriting A/B/C files or committing secrets? Which tests are missing?

**List problems only. For each, give the file or line, why it is a problem, and a concrete fix. Do not praise. Do not assume anything that is not written in the material above.**

## Review status

Not independently reviewed. This same chat must not be presented as the Goldfish review. Resolve findings before merging.
