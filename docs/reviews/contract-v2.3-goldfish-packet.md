# Goldfish review packet — Interface Contract v2.3

**Reviewer setup:** Paste this packet into a brand-new chat with no prior Shrinkhala conversation. The reviewer must see only this packet and the exact contract Section 1 plus the named implementation files. Do not give the reviewer the conversation history.

## Change being reviewed

The runtime contract uses a Pydantic `SwarmRunResult` model. The model is the validated Python API; callers that need a plain dictionary/JSON payload call `model_dump(mode="json")`. Both model and serialized mapping always contain `halted_at_turn`; a clean run has `None`/`null`.

```python
class SwarmRunResult(BaseModel):
    session_id: str
    events: list[AgentTurnEvent]
    halted_at_turn: Optional[int] = None

result = swarm.run("task")
result_dict = result.model_dump(mode="json")
```

## Files to include in the fresh review

1. `docs/INTERFACE_CONTRACT.md`, Section 1 and the v2.2/v2.3 history rows.
2. `src/shrinkhala_swarm/models.py` from the current integration branch.
3. `src/shrinkhala_swarm/core.py` from the current integration branch.
4. `src/shrinkhala_pipeline/pipeline.py` from the current integration branch.
5. `tests/test_swarm_result_contract.py` from the current integration branch.

The integration overlay intentionally preserves the current `src/shrinkhala_swarm/` source files; do not review the old Component A copy from the earlier ZIP.

## Review questions

Does the contract accurately describe the runtime model and dictionary serialization? Is `halted_at_turn` guaranteed on clean and halted runs? Can a component written only from this contract consume the model and the mapping unambiguously? Are field names/types/orderings or error cases missing? Do the tests cover the contract's observable guarantees?

**List problems only. For each, give the file or line, why it is a problem, and a concrete fix. Do not praise. Do not assume anything that is not written in the material above.**

## Review status

Not independently reviewed yet. A review performed in the same conversation is not an EGM Goldfish review. Resolve findings before merging the contract change.
