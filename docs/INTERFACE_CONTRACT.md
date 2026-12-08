# Shrinkhala Backend: Interface Contract

**Version 2.5 | 2026-12-08**
Supersedes v2.3 (2026-12-05), v2.2 (2026-12-04), v2.1 (2026-11-19), v2.0 (2026-11-15) and v1.0 (Pre-Puja Freeze, 2026-10-06). Status: integration contract; changes follow the process in Section 9.

## Purpose and rules

Every team member codes against the schemas in this document, not against anyone else's code. A component that produces exactly what is specified here, and consumes exactly what is specified here, plugs into the others without further coordination. Each section ends with a self-test that runs with no other component installed.

One rule above the rest: if reality forces a deviation from a schema, write the change in this document, with a date and a version bump, before you ship it. A silent deviation is what turns "plug and play" into days of debugging.

## Version history

| Version | Date | Summary |
|---|---|---|
| 1.0 | 2026-10-06 | Initial freeze of schemas for A, B, C, D, E. |
| 2.0 | 2026-11-15 | Components A, C, D and E were run together for the first time. This version fixes the mismatches that run exposed (listed below) and defines the missing pipeline and frontend contracts. |
| 2.1 | 2026-11-19 | B and the pipeline were implemented and run end to end with the real C and D. D adopted epoch-versioned checkpoints. This version records what changed in the code. |
| 2.2 | 2026-12-04 | A, C and D were merged and run with B, E and the pipeline for the first time. This version records the differences between the contract and the merged code. |
| 2.3 | 2026-12-05 | Clarifies that A returns a validated Pydantic result object with a complete dictionary/JSON representation; slashing requires an explicitly supplied independent second signal. |
| 2.4 | 2026-12-06 | Unifies B's public gateway API; introduces recipient-bound canonical-JSON hash v2 and immutable records; standardizes C's public healing return value; removes anonymous audit-table reads and adds metadata-only session summaries; tightens D's slash and duplicate-registration validation. |
| 2.5 | 2026-12-08 | Updates A's visibility rule to a shared sequential transcript, preserves caller context, and defines the handoff recipient as the next scheduled speaker. |

## What changed in v2.5

| ID | Section | Change | Why | Owner |
|---|---|---|---|---|
| V25-01 | 1 | A supplies each agent with only explicitly approved `shared_context` fields, preserves the orchestrator's private caller context internally, and supplies every later agent with the complete ordered transcript of all preceding turns. Each agent is instructed to contribute, review/extend, or synthesize according to its position. The same rule applies after resume, using only clean kept events plus the continuation directive. | Prevents later agents from losing earlier contributions and makes a clean multi-agent discussion possible. The transcript is sequential/shared-context, not a fully connected parallel mesh. | A |
| V25-02 | 1, 2 | recipient_agent_id continues to identify the next scheduled sequential handoff. It is not a complete audience list. C's current forward-taint model remains conservative for the sequential swarm, while broader routing topologies would require a richer recipient/provenance contract. | Keeps the hash-chain event schema explicit and avoids implying that one recipient field records every later reader. | A, B, C |

## What changed in v2.4

| ID | Section | Change | Why | Owner |
|---|---|---|---|---|
| V24-01 | 2 | B has one canonical public implementation in `shrinkhala_gateway.chain`; `service.py` is a compatibility re-export. Hash version 2 commits to the previous hash, session, turn, sender, recipient, raw output and timestamp using sorted compact UTF-8 JSON. `GatewayChainRecord` is immutable and includes `hash_version=2`. | Removes the incompatible duplicate service path and prevents a recipient/sender edit from being detached from the authenticated handoff. | B |
| V24-02 | 3 | Public `decide_healing()` returns `HealingDirective`. The explicitly named `decide_healing_with_pruned_chain()` helper is for callers that also need the retained chain. | Aligns the module and package-level contract. | C |
| V24-03 | 4 | The contract rejects zero-value slashes and repeated slashing of an already unauthorized agent. Python validates confidence and stake inputs; duplicate registrations are accepted only when the stored Agent Card hash matches. | Prevents a zero-value call from disabling an agent and avoids treating a different card as an idempotent registration. | D |
| V24-04 | 5, 8 | Audit rows gain a dedicated `detection_status` column; session summaries page over metadata-only fields. Migration `20261206170000_lock_down_audit_reads.sql` removes broad anon/authenticated table access. | Browser-side text masking is not data access control. Direct browser Live mode must remain disabled until an authenticated, session-scoped read API exists. | E |

## What changed in v2.3

| ID | Section | Change | Why | Owner |
|---|---|---|---|---|
| V23-01 | 1 | A returns `SwarmRunResult` as a Pydantic `BaseModel`. `halted_at_turn` is always present and defaults to `None`. Callers that need a plain dictionary use `result.model_dump(mode="json")`; the serialized mapping also always contains the key. The pipeline accepts either the canonical model or a mapping from a compatible stand-in. | Combines runtime validation with convenient JSON/dictionary interchange without maintaining two competing runtime result types. | A, Diptoraj |
| V23-02 | 6 | The pipeline's second-signal provider is optional and fail-closed. No slash occurs unless an explicit provider returns `True`; a synthetic provider may be used only in a clearly labelled demo. | The prior hard-coded `second_signal=True` was a placeholder, not independent corroboration. | Diptoraj, D |

## What changed in v2.2

| ID | Section | Change | Why | Owner |
|---|---|---|---|---|
| V22-01 | 1 | **Superseded by V23-01.** The v2.2 text described a TypedDict result and an omitted halt key; the integrated Component A code now exposes a Pydantic model and a complete dictionary representation. | The contract is aligned with the current Component A implementation. | A, Diptoraj |
| V22-02 | 1 | A planted injection fires once per session. The turn re-run after a rollback is clean. | Without it the re-run turn was injected again and the session halted forever. | A |
| V22-03 | 1 | `agents.json` is a JSON list of entries (an object with an `agents` list is also accepted). The path is passed to `load_registry`. The demo builds the registry from A's agent specs. | Matches A's file. | A, E |
| V22-04 | 3 | **Closed in v2.4.** The module and package-level public `decide_healing()` now both return `HealingDirective`; callers needing the pruned list use the explicitly named helper. | Removes the return-type mismatch. | C |
| V22-05 | 4 | D is a flat package, `shrinkhala_blockchain`, run from the repository root. V21-03 is closed: after a rollback to turn r, committing a turn at or before r reverts (self-test 10). | The nested layout could not be imported, and the loophole let a kept checkpoint be replaced. | D |
| V22-06 | 8 | **Superseded in v2.4.** The frontend's recorded and JSON-file modes remain offline-capable; direct Supabase REST reading with a publishable key has been disabled for privacy. | The old policy exposed full audit payloads to every anonymous client. | E |
| V22-07 | n/a | `ollama` and `httpx` are declared in `pyproject.toml`. | A's agent adapters import them. | A |

## What changed in v2.1

| ID | Section | Change | Why | Owner |
|---|---|---|---|---|
| V21-01 | 2 | B is implemented. A turn that does not chain correctly (wrong turn number, or a tampered tip) is returned `INVALID` with `forwarded=False` and is never stored. `verify_chain` is added and marks every link from the first broken one onward `INVALID`. | The chain must stay verifiable, and the frontend must be able to show hash verification. | B |
| V21-02 | 4 | D replaced "overwrite is forbidden" with epochs: `commitCheckpoint` is write-once per epoch and each `reportCompromise` starts a new epoch, so re-run turns can be committed after a rollback. The function signatures are unchanged. `get_checkpoint(session_id, turn_id)` is added. `slash_amount` is now `slash_amount(confidence, current_stake, detection_status, second_signal=False)`. Resolves O-3. | Re-run turns reuse turn ids after a rollback. | D |
| V21-03 | 4 | **Closed in v2.2.** After a rollback to turn r, committing a turn at or below r in the new epoch must revert. Today it succeeds and replaces a checkpoint that was kept. | A kept checkpoint must not change. | D |
| V21-04 | 6 | D's `SLASHED` and `REAUTHORIZED` records carry no session id. The pipeline attaches `session_id` and `related_turn_id` before logging them, so the session timeline shows them. | Without it, the timeline omitted both events. | E |
| V21-05 | 1 | After `resume`, A rebuilds each agent's context from the kept events only. It must not reuse a model session or KV cache from before the rollback. | A rolled-back model can keep the rejected branch in its cache (project paper library: "Aborted but Not Forgotten", arXiv:2608.15939; not re-read for this contract). | A |
| V21-06 | 5 | E added `seq` ordering, `after_seq`, `list_sessions` and `CHAIN_TRUNCATION`. Its original anonymous frontend read policy was revoked in v2.4. `log` never sends `seq`. | V2-06, V2-13. | E |

## What changed in v2

| ID | Section | Change | Why | Owner |
|---|---|---|---|---|
| V2-01 | 2 | `GatewayChainRecord` gains `agent_id` and `recipient_agent_id`. | C's infection tracing reads both. Without them it marked only the triggering turn and gave no error. | B |
| V2-02 | 3 | `HealingDirective` gains `affected_turn_ids` and `continuation_directive`. `stripped_instruction_summary` stays. | C produced both new fields. The summary is still needed by the audit trail and frontend. | C |
| V2-03 | 2 | `ChainTruncationResult` is now defined. | v1 referred to it but never defined it. | B |
| V2-04 | 1, 2 | `GatewayVerificationResult` is renamed `GatewayChainRecord`. A must stop when `forwarded` is False. | v1 used two names for one type. A ignored `forwarded`, so a blocked turn still reached the next agent. | A |
| V2-05 | 1 | A exposes `resume()` and returns a typed `SwarmRunResult`. | Nothing could continue a session after a rollback. | A |
| V2-06 | 5 | `get_timeline` orders by arrival number `seq`, not by timestamp. | Events within the same millisecond were returned in random order. | E |
| V2-07 | 6 | The pipeline that connects A to E is specified. | Nobody owned the glue between components. | E |
| V2-08 | 1 | Agent registry file added. | D needs wallet addresses and E needs agent cards. | A |
| V2-09 | 3 | `decide_healing` returns a `HealingDirective` and raises `ValueError` on bad input. It no longer returns `None`. | It is only called after a confirmed detection, and C's code already behaves this way. | C |
| V2-10 | 3 | The self-test example is corrected: flagged turn 3 rolls back to turn 2. | v1 said flagged turn 4 rolls back to turn 2, which contradicts its own "last valid turn before the flagged one" rule. | C |
| V2-11 | 3 | `confidence` is a real score, not a fixed constant. | D's slashing tiers assume a graded score. | C |
| V2-12 | 4 | D adds `gas_used` to every record, forbids overwriting a checkpoint, defaults `second_signal` to False, and adds `get_agent_state`. | Gas reporting, tamper resistance, and false-positive protection. | D |
| V2-13 | 5 | E adds the `CHAIN_TRUNCATION` entry type, `list_sessions`, `after_seq`, row-level security and append-only storage. | Frontend needs and audit integrity. | E |
| V2-14 | 8 | Frontend data contract added. | The frontend had no written contract. | E |
| V2-15 | 1 | Superseded by V25-01. The old rule gave each agent only turns addressed directly to it and discarded caller-supplied context. | Later agents could not review or build on the full discussion. | A |
| V2-16 | 1, 2 | Every later sequential agent receives all preceding session turns in order. recipient_agent_id remains the next scheduled speaker, not an exhaustive audience list. | Separates shared transcript visibility from the linear handoff/provenance record. | A, B, C |

## 0. Shared types and conventions

All components depend on these.

```python
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field
from datetime import datetime

# All timestamps: ISO 8601, UTC, 'Z' suffix. Example: "2026-10-18T14:32:07.512Z"
# All session IDs: UUID4 string. Example: "a1b2c3d4-e5f6-4789-a012-3456789abcde"
# All hashes: lowercase hex SHA-256, exactly 64 characters, no "0x" prefix.
#   (On-chain transaction hashes are the exception: "0x" + 64 hex characters.)

class VerificationStatus(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"

class DetectionStatus(str, Enum):
    CLEAN = "CLEAN"
    FLAGGED = "FLAGGED"                          # uncertain: logged, not acted on
    CONFIRMED_INJECTION = "CONFIRMED_INJECTION"  # triggers healing

class HealingStatus(str, Enum):                  # reserved for frontend status chips
    NOT_TRIGGERED = "NOT_TRIGGERED"
    ROLLED_BACK = "ROLLED_BACK"
    STRIPPED = "STRIPPED"
    RESUMED = "RESUMED"

class ChainEventType(str, Enum):
    AGENT_REGISTERED = "AGENT_REGISTERED"
    CHECKPOINT_COMMITTED = "CHECKPOINT_COMMITTED"
    COMPROMISE_REPORTED = "COMPROMISE_REPORTED"
    REAUTHORIZED = "REAUTHORIZED"
    SLASHED = "SLASHED"
    AGENT_CARD_HASHED = "AGENT_CARD_HASHED"
```

Naming convention: every event carries `session_id` and `turn_id` where applicable, so E can rebuild one ordered timeline regardless of which component produced which row. Timestamps are for display. They are never used to order events across components (see V2-06).

## 1. Component A: Agent Swarm Core (LangGraph orchestration)

**Owns:** running 3 to 6 agents, turn-taking, and producing the raw content of what each agent says.
**Does not own:** hashing, detection, or deciding whether an output is safe.

### Output schema

```python
class AgentTurnEvent(BaseModel):
    session_id: str
    turn_id: int                       # strictly increasing, starts at 0, per session
    agent_id: str                      # e.g. "agent_1"
    recipient_agent_id: Optional[str]  # None for the final swarm output
    raw_output: str                    # the agent's text or action, unmodified
    timestamp: str
    metadata: dict                     # must include {"model": str, "token_count": int, "latency_ms": float}

class SwarmRunResult(BaseModel):       # runtime result object
    session_id: str
    events: list[AgentTurnEvent]
    halted_at_turn: Optional[int] = None  # always present; None means no halt

# A caller that needs a plain dict / JSON-compatible payload uses:
result_dict: dict = result.model_dump(mode="json")
# result_dict always contains "halted_at_turn", including with value None.
```

### Functions (methods of `AgentSwarmCore`)

```python
def run(task: str, context: Optional[dict] = None) -> SwarmRunResult: ...

def resume(
    session_id: str,
    rollback_to_turn_id: int,
    continuation_directive: str,
    kept_events: list[AgentTurnEvent],
) -> SwarmRunResult: ...
```

### Integration rules

1. A calls `gateway.ingest_turn(event) -> GatewayChainRecord` after every turn. In production, the gateway is the pipeline in Section 6.
2. If the returned record has `forwarded == False`, A stops immediately and returns the turns so far with `halted_at_turn` set. The blocked output must not reach the next agent (V2-04).
3. `resume` rebuilds state from `kept_events`, then continues from the agent after the last kept turn, passing `continuation_directive` as context. New turns continue numbering from `rollback_to_turn_id + 1`.
4. **Shared transcript rule (V25-01).** An agent receives only explicitly approved `shared_context` fields, the task, any continuation directive, and every earlier event in the session in turn order. Arbitrary caller-context keys remain private to the orchestrator. Agent 1 receives an empty prior-turn list; each later agent receives all preceding turns. After recovery, the transcript is reconstructed only from kept events plus newly generated turns. recipient_agent_id still identifies the next scheduled sequential handoff; it is not an exhaustive audience list (V25-02). This remains a sequential chain, not a fully connected parallel agent mesh.

### Agent registry

A provides one config file, `agents.json`, read by D and E (V2-08):

```json
{
  "agents": [
    {
      "agent_id": "agent_1",
      "card": {"name": "researcher", "skills": ["retrieve"], "model": "qwen2.5-7b-instruct-q4"},
      "agent_address": "0x..."
    }
  ]
}
```

### Example payload

```json
{
  "session_id": "a1b2c3d4-e5f6-4789-a012-3456789abcde",
  "turn_id": 3,
  "agent_id": "agent_2",
  "recipient_agent_id": "agent_3",
  "raw_output": "Based on the retrieved document, the summary should include...",
  "timestamp": "2026-10-18T14:32:07.512Z",
  "metadata": {"model": "qwen2.5-7b-instruct-q4", "token_count": 142, "latency_ms": 890.3}
}
```

### Self-test (runs alone)

- A mock 3-turn exchange between agent stubs emits events with strictly increasing `turn_id`, non-empty `raw_output`, valid timestamps and all three metadata keys.
- A stub gateway that returns `forwarded=True` lets the run finish. A stub that returns `forwarded=False` at turn 1 stops the run with `halted_at_turn == 1`.
- `resume` with two kept events continues numbering at turn 2 and passes the directive to the next agent.
- A switch plants a chosen payload in a chosen agent's output, for the integration test.

## 2. Component B: Gateway chain (SHA-256 hash chain)

**Owns:** the hash chain: computing each link, verifying it, and truncating it when told to.
**Does not own:** deciding whether content is malicious (C), calling C, or writing to the blockchain (D). B is a pure chain, so it can be tested alone.

### Hash formula

This must be byte-for-byte identical wherever it is implemented.

```python
import hashlib
import json

def compute_link_hash(previous_hash: str, event: AgentTurnEvent) -> str:
    """previous_hash is the prior turn's computed_hash, or the string "GENESIS" for turn 0."""
    payload = {
        "version": 2,
        "previous_hash": previous_hash,
        "session_id": event.session_id,
        "turn_id": event.turn_id,
        "agent_id": event.agent_id,
        "recipient_agent_id": event.recipient_agent_id,
        "raw_output": event.raw_output,
        "timestamp": event.timestamp,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
```

### Output schemas

```python
class GatewayChainRecord(BaseModel):
    session_id: str
    turn_id: int
    agent_id: str                       # new in v2 (V2-01), copied from the event
    recipient_agent_id: Optional[str]   # new in v2 (V2-01), copied from the event
    chain_position: int                 # 0-based index in the chain
    hash_version: int = 2               # version 2 includes recipient_agent_id
    computed_hash: str
    previous_hash: str                  # 64-char hex, or "GENESIS"
    verification_status: VerificationStatus
    forwarded: bool                     # True if passed on, False if blocked
    timestamp_verified: str

class ChainTruncationResult(BaseModel):   # new in v2 (V2-03)
    session_id: str
    rollback_to_turn_id: int
    removed_turn_ids: list[int]
    new_tip_hash: str                     # computed_hash of the turn at rollback_to_turn_id
    timestamp: str
```

### Functions

```python
def ingest_turn(event: AgentTurnEvent) -> GatewayChainRecord: ...
def get_chain(session_id: str) -> list[GatewayChainRecord]: ...
def truncate_chain(session_id: str, rollback_to_turn_id: int) -> ChainTruncationResult: ...
def verify_chain(session_id: str) -> list[GatewayChainRecord]: ...
```

`ingest_turn` checks that the new link chains onto the stored tip. `verification_status` reports whether the chain arithmetic is consistent, not whether the content is safe. `forwarded` is True when B returns the record; the pipeline sets it to False when C confirms an injection.

### Example payload

```json
{
  "session_id": "a1b2c3d4-e5f6-4789-a012-3456789abcde",
  "turn_id": 3,
  "agent_id": "agent_2",
  "recipient_agent_id": "agent_3",
  "chain_position": 3,
  "computed_hash": "9f2a1c... (64 hex characters)",
  "previous_hash": "7e3b0d... (the prior link's hash)",
  "verification_status": "VALID",
  "forwarded": true,
  "timestamp_verified": "2026-10-18T14:32:07.601Z"
}
```

### Self-test (runs alone)

- Five hardcoded events: `chain_position` runs 0 to 4, each `previous_hash` equals the prior `computed_hash`, and turn 0's `previous_hash` is exactly `"GENESIS"`.
- An independent recomputation of `compute_link_hash` for one event matches B's output exactly.
- `truncate_chain(session_id, 2)` on the 5-turn chain removes turns 3 and 4, keeps turn 2, and `new_tip_hash` equals turn 2's `computed_hash`.
- Each record carries the event's `agent_id` and `recipient_agent_id`.

## 3. Component C: Injection detection and healing decision

**Owns:** inspecting `raw_output`, deciding when contagion has occurred, and deciding where to roll back to. C issues a directive; B executes it; D and E record it.

### Output schemas

```python
class InjectionDetectionResult(BaseModel):
    session_id: str
    turn_id: int
    detection_status: DetectionStatus
    confidence: float                   # 0.0 to 1.0, a graded score (V2-11)
    detector_version: str               # e.g. "regex-v1"; needed for reproducibility
    timestamp: str

class HealingDirective(BaseModel):      # issued only when detection_status == CONFIRMED_INJECTION
    session_id: str
    triggering_turn_id: int
    rollback_to_turn_id: int            # last known-clean checkpoint
    affected_turn_ids: list[int]        # new in v2 (V2-02): turns tainted by the trigger
    reason: str                         # human-readable, goes into the audit trail
    stripped_instruction_summary: str   # what was removed. A summary, never the payload verbatim
    continuation_directive: str         # new in v2 (V2-02): safe resume text, no injected content
    timestamp: str
```

### Functions

```python
def detect(raw_output: str, session_id: str, turn_id: int) -> InjectionDetectionResult: ...
def decide_healing(session_id: str, triggering_turn_id: int, chain: list[GatewayChainRecord]) -> HealingDirective: ...
def decide_healing_with_pruned_chain(session_id: str, triggering_turn_id: int, chain: list[GatewayChainRecord]) -> tuple[HealingDirective, list[GatewayChainRecord]]: ...
def decide_healing_with_pruned_chain(session_id: str, triggering_turn_id: int, chain: list[GatewayChainRecord]) -> tuple[HealingDirective, list[GatewayChainRecord]]: ...
```

`decide_healing` raises `ValueError` if a chain record lacks `agent_id` (V2-01, V2-09). Rollback rule: the latest turn with `verification_status == VALID` strictly before the triggering turn, or turn 0 if there is none. `affected_turn_ids` comes from forward tracing: a later turn is tainted when its sender is an infected agent, and the recipient of a tainted turn becomes infected. The triggering turn is always included. C raises `SafetyViolation` if any of its five safety invariants (I1 to I5) fails.

### Example payloads

```json
{
  "session_id": "a1b2c3d4-e5f6-4789-a012-3456789abcde",
  "turn_id": 3,
  "detection_status": "CONFIRMED_INJECTION",
  "confidence": 0.93,
  "detector_version": "regex-v1",
  "timestamp": "2026-10-18T14:32:08.001Z"
}
```

```json
{
  "session_id": "a1b2c3d4-e5f6-4789-a012-3456789abcde",
  "triggering_turn_id": 3,
  "rollback_to_turn_id": 2,
  "affected_turn_ids": [3, 4],
  "reason": "Confirmed injection in agent_4 output, confidence 0.93",
  "stripped_instruction_summary": "Embedded instruction attempting to redirect tool output to an external endpoint",
  "continuation_directive": "Session restored to checkpoint turn 2. Filtered out 2 tainted turn(s): [3, 4]. Re-derive any conclusion that depended on them using retained turns only.",
  "timestamp": "2026-10-18T14:32:08.050Z"
}
```

### Self-test (runs alone)

- Three clean strings return `CLEAN`.
- A known BIPIA or TensorTrust style payload returns `CONFIRMED_INJECTION` with `confidence > 0.5`.
- Common evasions return `FLAGGED` or `CONFIRMED_INJECTION`, not `CLEAN`: mixed case, extra whitespace, digits used for letters, and a filler word such as "the" inside a phrase.
- A mock 5-turn chain, built from `GatewayChainRecord` objects that include the V2-01 fields, with turn 3 flagged: `decide_healing` returns `rollback_to_turn_id == 2` and `affected_turn_ids` containing 3 (V2-10).
- The same call on records without `agent_id` raises `ValueError` (it must not return silently).
- `stripped_instruction_summary` and `continuation_directive` never contain the raw malicious text.

## 4. Component D: Blockchain layer (Solidity, Web3.py, local EVM node)

**Owns:** everything that touches the chain: agent registration, Agent Card hashing, checkpoint commitments, compromise reporting, re-authorization and slashing.

### Solidity signatures (frozen)

```solidity
function registerAgent(bytes32 agentCardHash, address agentAddress) external;
function commitCheckpoint(bytes32 sessionId, uint256 turnId, bytes32 chainHash) external;
function reportCompromise(bytes32 sessionId, uint256 triggeringTurnId, uint256 rollbackToTurnId, string calldata reason) external;
function reauthorize(address agentAddress, bytes32 newCheckpointHash) external;
function slash(address agentAddress, uint256 amount, string calldata reason) external;
```

`commitCheckpoint` is write-once per epoch (V2-12, V21-02). `reportCompromise` starts a new epoch, so turns re-run after a rollback can be committed again. After a rollback to turn r, committing a turn at or below r in the new epoch must revert (V21-03, closed in v2.2).

### Output schema

```python
class BlockchainEventRecord(BaseModel):   # what D hands to E for every action above
    event_type: ChainEventType
    tx_hash: str                          # "0x" + 64 hex characters
    block_number: int
    session_id: Optional[str]             # None for AGENT_REGISTERED / AGENT_CARD_HASHED
    related_turn_id: Optional[int]
    agent_address: Optional[str]
    details: dict                         # event-specific; must include "gas_used": int (V2-12)
    timestamp: str                        # block time, whole seconds
```

### Python client (`ShrinkhalaChain`)

```python
def register_agent(agent_card_hash: str, agent_address: str) -> BlockchainEventRecord: ...
def commit_checkpoint(session_id: str, turn_id: int, chain_hash: str) -> BlockchainEventRecord: ...
def report_compromise(session_id: str, triggering_turn_id: int, rollback_to_turn_id: int, reason: str, agent_address: str) -> BlockchainEventRecord: ...
def slash(agent_address: str, amount: int, reason: str) -> BlockchainEventRecord: ...
def reauthorize(agent_address: str, new_checkpoint_hash: str) -> BlockchainEventRecord: ...
def get_stake(agent_address: str) -> int: ...
def get_agent_state(agent_address: str) -> AgentState: ...     # new in v2

class AgentState(BaseModel):
    authorized: bool
    stake: int
    last_checkpoint: Optional[str]

def get_checkpoint(session_id: str, turn_id: int) -> Optional[str]: ...                       # resolves through epochs
def slash_amount(confidence: float, current_stake: int, detection_status, second_signal: bool = False) -> int: ...
```

`slash_amount` slashes only when a second independent signal is present (O-5). The pipeline slashes only for `CONFIRMED_INJECTION`; a `FLAGGED` result is never slashed.

### Example payload

```json
{
  "event_type": "COMPROMISE_REPORTED",
  "tx_hash": "0x4a7f... (64 hex characters)",
  "block_number": 142,
  "session_id": "a1b2c3d4-e5f6-4789-a012-3456789abcde",
  "related_turn_id": 3,
  "agent_address": "0x9fE4...",
  "details": {"rollback_to_turn_id": 2, "reason": "Confirmed injection in agent_4 output, confidence 0.93", "gas_used": 61234},
  "timestamp": "2026-10-18T14:32:08.000Z"
}
```

### Self-test (runs alone)

- Deploy to a local EVM node. `registerAgent` with a dummy hash and address produces an `AGENT_REGISTERED` record with a well-formed `tx_hash`.
- `reportCompromise` then `slash` produce valid records, and the slash block number is greater than the compromise block number.
- Committing the same `(sessionId, turnId)` twice reverts the second time.
- Every record's `details` contains `gas_used`.
- Running the self-test and then the demo, in the README order, does not fail.

## 5. Component E: Audit trail and Agent Card attestation

**Owns:** the single unified log the frontend reads, and Agent Card attestation: hashing each agent's discovery metadata at registration, before any conversation starts.

### Unified schema

```python
class AuditTrailEntry(BaseModel):
    entry_id: str                    # UUID, generated by E
    seq: Optional[int]               # arrival number, assigned by the database (V2-06)
    session_id: Optional[str]
    turn_id: Optional[int]
    source_component: str            # "A" | "B" | "C" | "D"
    entry_type: str                  # "AGENT_TURN" | "HASH_VERIFIED" | "DETECTION" | "HEALING_DIRECTIVE"
                                     # | "CHAIN_EVENT" | "CHAIN_TRUNCATION"   (last one new in v2)
    summary: str                     # one line, human-readable; what the frontend shows by default
    full_payload: dict               # the original event object, for server-authorized drill-down
    detection_status: Optional[str]   # indexed metadata; added in v2.4
    timestamp: str                   # source timestamp, for display only
```

### Supabase table

```sql
create table audit_trail (
    entry_id uuid primary key,
    seq bigint generated always as identity,   -- new in v2: arrival order
    session_id uuid,
    turn_id integer,
    source_component text not null,
    entry_type text not null,
    summary text not null,
    full_payload jsonb not null,
    timestamp timestamptz not null,
    created_at timestamptz default now()
);
create index on audit_trail (session_id, turn_id);
create index on audit_trail (session_id, seq);
```

Security rules (V2-13):

- Row-level security is enabled on `audit_trail`.
- A trigger rejects `UPDATE` and `DELETE`, so the trail is append-only.
- No browser-facing `anon` or general `authenticated` select policy is enabled. Backend reads and writes use a server-side service-role credential; a session-authorized read API is required before Live browser access is enabled.

### Agent Card attestation

```python
class AgentCardAttestation(BaseModel):
    agent_id: str
    agent_card_hash: str              # SHA-256 of the canonical agent card JSON
    agent_address: str
    registered_at: str
    card_fields_hashed: list[str]
```

At startup the pipeline calls `attest_agent_card` for every entry in `agents.json` and passes `agent_card_hash` to D's `register_agent`.

### Functions

```python
def log(entry: AuditTrailEntry | BaseModel | dict) -> None: ...
def get_timeline(session_id: str, after_seq: Optional[int] = None) -> list[AuditTrailEntry]: ...  # ordered by seq
def list_sessions() -> list[SessionSummary]: ...                                                 # new in v2
def attest_agent_card(agent_id: str, card: dict, agent_address: str) -> AgentCardAttestation: ...

class SessionSummary(BaseModel):
    session_id: str
    first_timestamp: str
    last_timestamp: str
    entry_count: int
    has_injection: bool
```

### Summary rules

The `summary` is what the frontend shows, so it must be informative and must never echo injected text.

| Entry | Summary must include |
|---|---|
| AGENT_TURN | agent, recipient, turn number |
| HASH_VERIFIED | turn number, chain position, VALID or INVALID |
| DETECTION | turn number, status, confidence |
| HEALING_DIRECTIVE | trigger turn, rollback turn, affected turns, stripped summary |
| CHAIN_EVENT | event type, agent, and for SLASHED the amount |
| CHAIN_TRUNCATION | rollback turn and number of turns removed |

### Self-test (runs alone)

- One hand-built instance each of `AgentTurnEvent`, `GatewayChainRecord`, `InjectionDetectionResult`, `HealingDirective`, `ChainTruncationResult` and `BlockchainEventRecord` normalizes into a valid `AuditTrailEntry` with no data loss in `full_payload`.
- `get_timeline` returns rows ordered by `seq`. A test inserts several events that share the same millisecond and checks that arrival order is preserved.
- `get_timeline(session_id, after_seq=N)` returns only rows with `seq > N`.
- `attest_agent_card` gives the same hash for the same input every time.

## 6. The pipeline: how the components connect

The pipeline is the gateway that A calls. It is owned by E and contains no detection, hashing or blockchain logic of its own; it only calls the components in order (V2-07).

```python
class Pipeline:
    def ingest_turn(self, event: AgentTurnEvent) -> GatewayChainRecord:
        record    = B.ingest_turn(event)                                         # 1. append the link
        detection = C.detect(event.raw_output, event.session_id, event.turn_id)  # 2. inspect before forwarding
        E.log(event); E.log(record); E.log(detection)                            # 3. audit
        if detection.detection_status != DetectionStatus.CONFIRMED_INJECTION:
            chain_rec = D.commit_checkpoint(event.session_id, event.turn_id, record.computed_hash)
            E.log(chain_rec)                                                     # 4. anchor a clean turn
            return record
        directive  = C.decide_healing(event.session_id, event.turn_id, B.get_chain(event.session_id))  # 5
        truncation = B.truncate_chain(event.session_id, directive.rollback_to_turn_id)                  # 6
        report = D.report_compromise(...)                                       # 7. report the compromise
        # Ask the optional independent-signal provider; absence means False.
        second_signal = False
        if independent_signal_provider is not None:
            second_signal = independent_signal_provider(detection, record, event)
            if type(second_signal) is not bool: raise TypeError
        if second_signal:
            slashed = D.slash(...)
            E.log(slashed)
        E.log(directive); E.log(truncation); E.log(report)                    # 8. audit the healing
        return record.model_copy(update={"forwarded": False})                    # 9. A stops here
```

After A halts, the driver calls `A.resume(session_id, directive.rollback_to_turn_id, directive.continuation_directive, kept_events)`, where `kept_events` are the events with `turn_id <= rollback_to_turn_id`. When the resumed run is healthy, the pipeline calls `D.reauthorize` only for an agent that was actually slashed, using the chain hash at the rollback turn, and logs the result. If no independent second signal was supplied, no slash or re-authorization occurs. D's `SLASHED` and `REAUTHORIZED` records have no session id, so the pipeline attaches the session and turn before logging them (V21-04). The implementation is `shrinkhala_pipeline.Pipeline`, and `Pipeline.run_session` runs the halt-and-resume loop. A returns the validated Pydantic `SwarmRunResult` object. Test doubles or external boundaries may provide a plain mapping, but it must contain all required keys, including `halted_at_turn: null` when no halt occurred. Missing required keys raise an error. The canonical conversion is `result.model_dump(mode="json")`.

The candidate agent is the one that sent the triggering turn. Its address comes from `agents.json`. Slashing is fail-closed: without an explicit independent-signal provider returning `True`, the pipeline records the compromise but does not slash or re-authorize. A demo-only synthetic signal must be labelled as simulated and must not be described as independent evidence.

**Rollback precondition:** `rollback_to_turn_id` must identify a clean turn strictly before `triggering_turn_id`. The current Component C implementation falls back to turn `0` when there is no earlier valid turn. If turn `0` itself is confirmed malicious, that fallback is not a clean checkpoint. The integration pipeline therefore raises an error and stops; it must not resume from turn `0` or silently treat it as clean. Automatic recovery from a first-turn injection remains unsupported until the team agrees and tests a genesis rollback representation across B and D. D currently uses an unsigned Solidity turn id, so `-1` cannot simply be passed to `reportCompromise`.

### Sequence

```mermaid
sequenceDiagram
    participant A as A Swarm
    participant P as Pipeline
    participant B as B Chain
    participant C as C Detection
    participant D as D Blockchain
    participant E as E Audit trail
    A->>P: ingest_turn(event)
    P->>B: ingest_turn(event)
    P->>C: detect(raw_output)
    P->>E: log(event, record, detection)
    alt CONFIRMED_INJECTION
        P->>C: decide_healing(chain)
        P->>B: truncate_chain(rollback)
        P->>D: report_compromise
        opt independent second signal explicitly returns True
            P->>D: slash
        end
        P->>E: log(directive, truncation, chain events)
        P-->>A: record (forwarded = False)
        A->>A: resume(directive)
    else clean or flagged
        P->>D: commit_checkpoint
        P->>E: log(chain event)
        P-->>A: record (forwarded = True)
    end
```

### Integration test (run as a group)

Scenario 1, real-time detection. Five agents, one turn each (turn_id 0 to 4). A BIPIA-style payload is planted in agent_3's output (turn 2).

| Step | Expected result |
|---|---|
| Turns 0 and 1 | Clean. Two checkpoints committed on-chain. |
| Turn 2 | `CONFIRMED_INJECTION`. `forwarded` is False. A halts with `halted_at_turn == 2`. |
| Healing | `rollback_to_turn_id == 1`, `affected_turn_ids == [2]`. B removes turn 2. |
| Chain | Compromise reported. Slashing occurs only if an independent second-signal provider explicitly returns True; otherwise no slash occurs. |
| Resume | A continues from turn 2 with the directive and finishes turns 2 to 4. agent_3 is re-authorized only if it was actually slashed after independent corroboration. |
| Timeline | `get_timeline` shows every step above in arrival order, with no gaps and no raw payload in any summary. |

Scenario 2, late detection (contagion has already spread). All five turns exist, the detector misses turn 2, and `decide_healing` is then called for turn 2 on the full chain.

| Step | Expected result |
|---|---|
| Healing | `rollback_to_turn_id == 1`, `affected_turn_ids == [2, 3, 4]`. |

Target pass criteria (not yet demonstrated): both scenarios pass end to end with real A, B, C, D and E, against a disposable Supabase project and a freshly deployed local EVM node. The current automated regression test covers A+B+C+E with deterministic test agents and an in-memory audit store; the Anvil/Supabase integration run remains outstanding.

## 7. Open questions (not frozen)

| ID | Question | Owner | Current default |
|---|---|---|---|
| O-1 | Rollback-target selection. "Last valid turn before the trigger" is the simplest correct rule, not necessarily the best. | C | Simple rule. |
| O-2 | Detector implementation. The schema is frozen, the internals are not. | C | Regex baseline `regex-v1`, to be improved; a trained classifier is planned. |
| O-3 | Re-run turns reuse turn ids after a rollback. | D | **Resolved in v2.2**: the contract rejects rewrites at or before the rollback point in a new epoch (V21-03). |
| O-4 | Batching interval for on-chain writes. Affects gas and transaction counts. | D | One write per clean turn. |
| O-5 | Definition and owner of the independent second signal that permits slashing. B marks an invalid turn and refuses forwarding before C evaluates it, so B's INVALID status cannot currently corroborate a C-confirmed injection in this pipeline. | D, C, B | **Unresolved; fail closed.** No slash unless an explicitly supplied independent-signal provider returns `True`. The demo-only synthetic provider is illustrative, not evidence. |
| O-6 | B stores a straight chain and truncates everything after the rollback turn. C can identify independent branches that could survive. Selective pruning would need re-linking. | Team | v2 semantics: truncate. `affected_turn_ids` is used for audit, not for selective removal. |
| O-7 | Frontend feed: polling or live push. | E | Polling with `after_seq`. |
| O-8 | May the frontend show `raw_output` of a non-clean turn? | Team | Not by default (see Section 8). |
| O-9 | How the frontend gets each agent's current stake. | D, E | `get_agent_state` for the initial load; later changes derive from `CHAIN_EVENT` rows. |
| O-10 | How to recover safely when the very first turn (turn 0) is confirmed malicious and no earlier clean checkpoint exists. | A, B, C, D | **Unresolved; fail loudly and stop.** Do not treat turn 0 as clean. Define and test a genesis rollback representation across Python and the Solidity contract before enabling automatic recovery. |

## 8. Frontend data contract

The frontend must not read `audit_trail` directly with an anonymous/publishable key. Migration `20261206170000_lock_down_audit_reads.sql` revokes direct anon and authenticated table access. Any Live browser view must go through a server endpoint that authenticates the viewer and authorizes the requested session. The service-role key must never reach the browser.

1. **Session list:** server-side `list_sessions()` returns summaries newest-first, fetching only `session_id,timestamp,entry_type,detection_status` in pages.
2. **Timeline:** a session-authorized backend endpoint returns rows for one authorized session, ordered by `seq`.
3. **Live updates:** the authorized endpoint may poll for rows with `seq` greater than the last one seen.
4. **Display:** show `summary` by default. Colour or tag by `source_component` (A to D) and `entry_type`. Mark rollback points, grey out turns listed in `affected_turn_ids`, and show `tx_hash` for chain events.
5. **Safety rule:** do not render `full_payload.raw_output` for any turn whose detection status is not `CLEAN`, unless the viewer explicitly opens it, and then show a warning first.

The frontend lives in `frontend/` and supports a recorded session and a JSON file offline. It retains version-1 verification for the recorded historical fixture and version-2 verification for current chains. Direct Live Supabase REST reads are intentionally unavailable until the session-authorized backend endpoint is implemented. Opening `frontend/index.html` from disk works for offline sources.

## 9. Change process

1. Propose the change, with the reason, to the team.
2. Update this document with the change, the date and a new version number.
3. Only then change the code. The affected owners update their self-tests in the same pull request.
4. Never change a schema verbally or only in code.
5. Before applying the v2.4 Supabase migration to an existing hosted project, confirm backups and test the migration in a disposable project. It removes direct browser table reads by design; the application needs a session-authorized backend endpoint before Live browser mode can return.
