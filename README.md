# Shrinkhala Component E

This package implements Component E's unified audit trail and Agent Card
attestation. It only owns the E interfaces; the other components' event
schemas are accepted as input and retained in each entry's `full_payload`.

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
