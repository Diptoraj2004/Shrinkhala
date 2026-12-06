# Component D changes

## Integration build (5 December 2026)

- Flattened the package so it imports as `shrinkhala_blockchain` from the repository root.
- Added epoch-versioned checkpoints and the rollback-point guard (V21-03).
- Added `gas_used` to transaction event details and `get_agent_state`.
- Added a ten-case Anvil self-test, including the kept-checkpoint rewrite regression.
- Kept the slash policy fail-closed by default: `second_signal=False` unless a caller supplies independently corroborated evidence.

The contract and Python client require Asitava's review before the integration pull request is merged.
