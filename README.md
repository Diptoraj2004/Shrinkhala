# Shrinkhala Components B and E

This repository implements Component B's gateway/hash chain and Component E's
unified audit trail and Agent Card attestation. B and E are separate Python
packages: `shrinkhala_gateway` and `shrinkhala_audit`. The gateway keeps its
session chains in process memory; durable chain storage is not part of the
Component B interface contract.

## Setup

Install the package and its test dependency:

```powershell
python -m pip install -e ".[test]"
```

Apply `supabase/migrations/20261110140000_create_audit_trail.sql` to the
Supabase project before writing or reading audit entries. Set `SUPABASE_URL`
and `SUPABASE_SERVICE_ROLE_KEY` in the runtime environment. For local
development, `SUPABASE_KEY` is also accepted as the key variable.

## API

- `shrinkhala_gateway.ingest_turn(event)` appends a contract-validated agent
  turn to the session chain and returns a `GatewayChainRecord`. New records
  have `forwarded=False` while awaiting Component C's detection result.
- `shrinkhala_gateway.get_chain(session_id)` returns the chain in append order.
- `shrinkhala_gateway.truncate_chain(session_id, rollback_to_turn_id)` keeps
  the target turn and removes later turns. `-1` removes the entire chain when
  there is no valid checkpoint; the result reports removed turn IDs and the
  resulting tip hash (`GENESIS` for an empty chain).
- `shrinkhala_gateway.compute_link_hash(previous_hash, event)` exposes the
  exact SHA-256 formula from the interface contract.
- `log(event)` accepts an `AuditTrailEntry` or a Pydantic model/dictionary for
  Component A, B, C, or D; it normalizes and inserts one row.
- `get_timeline(session_id)` returns `AuditTrailEntry` rows ordered by
  timestamp, with `entry_id` as a stable tie-breaker.
- `attest_agent_card(agent_id, card, agent_address)` returns a SHA-256
  attestation over compact, sorted-key UTF-8 JSON. All top-level card field
  names are listed in `card_fields_hashed`.

Component D's frozen `BlockchainEventRecord` has no timestamp field, so its
audit entry is stamped with the UTC time it is received. Existing timestamps
are normalized to UTC with a `Z` suffix.

Run the isolated tests with:

```powershell
python -m pytest
```
