# Component E: Audit trail and Agent Card attestation

This package implements the unified audit trail and Agent Card attestation defined in Section 5 of the [Interface Contract](../../docs/INTERFACE_CONTRACT.md). It owns the E interfaces. The schemas of Components A, B, C and D are accepted as input and kept whole in each entry's `full_payload`.

## Setup

Install the project from the repository root:

```bash
python -m pip install -e ".[test]"
```

Apply every file in `supabase/migrations/` to the Supabase project, in filename order, before writing or reading entries. Set `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` in the runtime environment. `SUPABASE_KEY` is accepted as a fallback name.

## API

| Function | Behaviour |
|---|---|
| `log(event)` | Accepts an `AuditTrailEntry`, or a Pydantic model or dictionary from Component A, B, C or D. Normalizes it and inserts one row. |
| `get_timeline(session_id, after_seq=None)` | Returns `AuditTrailEntry` rows in arrival order (`seq`). With `after_seq`, only newer rows, for polling. |
| `list_sessions()` | One `SessionSummary` per session, newest first, with the entry count and whether an injection was confirmed. |
| `attest_agent_card(agent_id, card, agent_address)` | Returns a SHA-256 attestation over compact, sorted-key UTF-8 JSON. All top-level card field names are listed in `card_fields_hashed`. |

`log` never sends `seq`. The database assigns it. Chain truncations from B are stored as `CHAIN_TRUNCATION` entries. Summaries describe each event and never repeat an agent's raw output.

Timestamps are normalized to UTC with a `Z` suffix. If an incoming record has no timestamp, only Component D's records are accepted and are stamped with the UTC time they are received; any other component's missing timestamp raises an error.

## Tests

```bash
python -m pytest
```

The tests use `shrinkhala_audit.testing.InMemorySupabase`, a stand-in for the Supabase client, so they need no network access or credentials. It also lets the demo run offline.
