"""
Component D self-test.   python -m shrinkhala_blockchain.self_test

Tests 1-5 are the Section 4 self-tests from the interface contract (+ the slash cap).
Tests 6-10 cover the review changes (write-once checkpoints, agent state, gas_used, slash rules).
Every run uses brand-new wallets and session ids, so it can be repeated without redeploying.
"""
import hashlib
import re
import uuid

from .blockchain_client import ShrinkhalaChain, new_agent_address
from .models import ChainEventType, DetectionStatus
from .slashing_policy import slash_amount

TX_RE = re.compile(r"^0x[0-9a-f]{64}$")
CONFIRMED = DetectionStatus.CONFIRMED_INJECTION


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def expect_revert(call) -> str:
    """Run call(); it must fail (the contract reverted). Returns the error text."""
    try:
        call()
    except Exception as e:                      # web3 raises ContractLogicError or similar
        return str(e)
    raise AssertionError("expected the contract to revert, but it succeeded")


def main():
    chain = ShrinkhalaChain()
    records = []                                 # every record, checked for gas_used at the end
    agent = new_agent_address()                  # fresh wallet each run
    session = str(uuid.uuid4())

    # Test 1: registerAgent
    r = chain.register_agent(sha("dummy agent card"), agent); records.append(r)
    assert r.event_type == ChainEventType.AGENT_REGISTERED
    assert TX_RE.match(r.tx_hash), r.tx_hash
    assert r.session_id is None
    print("PASS 1 registerAgent ->", r.tx_hash[:12], "block", r.block_number)

    # Test 2: commitCheckpoint
    c = chain.commit_checkpoint(session, 2, sha("turn 2")); records.append(c)
    assert c.event_type == ChainEventType.CHECKPOINT_COMMITTED and c.related_turn_id == 2
    print("PASS 2 commitCheckpoint")

    # Test 3: reportCompromise then slash, block numbers must go up
    comp = chain.report_compromise(session, 4, 2, "Confirmed injection, confidence 0.93", agent)
    amount = slash_amount(0.93, chain.get_stake(agent), CONFIRMED,
                          second_signal=True)   # controlled policy-test input; not a live corroboration source
    sl = chain.slash(agent, amount, "Confirmed injection, confidence 0.93")
    records += [comp, sl]
    assert comp.event_type == ChainEventType.COMPROMISE_REPORTED
    assert comp.details["rollback_to_turn_id"] == 2
    assert sl.event_type == ChainEventType.SLASHED and sl.details["amount"] == 600
    assert sl.block_number > comp.block_number
    expect_revert(lambda: chain.slash(agent, 0, "zero slash must not disable an agent"))
    expect_revert(lambda: chain.slash(agent, 1, "already disabled agent cannot be slashed twice"))
    print("PASS 3 reportCompromise + slash, zero and repeated slashes rejected")

    # Test 4: reauthorize after healing
    re_ = chain.reauthorize(agent, sha("turn 2")); records.append(re_)
    assert re_.event_type == ChainEventType.REAUTHORIZED
    print("PASS 4 reauthorize")

    # Test 5: slash never goes below zero
    big = chain.slash(agent, 10**6, "overflow check"); records.append(big)
    assert big.details["remaining_stake"] == 0
    print("PASS 5 slash capped at remaining stake")

    # Test 6: checkpoints are write-once; re-run turns after a rollback go in a new epoch
    s2 = str(uuid.uuid4())
    for t in range(4):
        records.append(chain.commit_checkpoint(s2, t, sha(f"old turn {t}")))
    expect_revert(lambda: chain.commit_checkpoint(s2, 2, sha("tampered turn 2")))
    assert chain.get_checkpoint(s2, 2) == sha("old turn 2")          # unchanged
    records.append(chain.report_compromise(s2, 3, 1, "test rollback to turn 1"))
    assert chain.get_checkpoint(s2, 1) == sha("old turn 1")          # kept (<= rollback point)
    assert chain.get_checkpoint(s2, 2) is None                       # discarded by the rollback
    rerun = chain.commit_checkpoint(s2, 2, sha("re-run turn 2")); records.append(rerun)
    assert rerun.details["epoch"] == 1
    assert chain.get_checkpoint(s2, 2) == sha("re-run turn 2")       # new epoch value
    assert chain.get_checkpoint(s2, 3) is None                       # not re-run yet
    expect_revert(lambda: chain.commit_checkpoint(s2, 2, sha("tampered again")))
    print("PASS 6 checkpoints write-once, re-run after rollback stored in new epoch")

    # Test 7: get_agent_state
    a2 = new_agent_address()
    assert chain.get_agent_state(a2) is None                         # never registered
    records.append(chain.register_agent(sha("card 2"), a2))
    st = chain.get_agent_state(a2)
    assert st.authorized is True and st.stake == 1000 and st.last_checkpoint is None
    expect_revert(lambda: chain.slash(a2, 0, "zero slash must not disable an agent"))
    assert chain.get_agent_state(a2).authorized is True
    records.append(chain.slash(a2, 100, "state check"))
    expect_revert(lambda: chain.slash(a2, 1, "already disabled agent cannot be slashed twice"))
    st = chain.get_agent_state(a2)
    assert st.authorized is False and st.stake == 900
    records.append(chain.reauthorize(a2, sha("clean cp")))
    st = chain.get_agent_state(a2)
    assert st.authorized is True and st.last_checkpoint == sha("clean cp")
    print("PASS 7 get_agent_state")

    # Test 8: gas_used in every record
    assert all(isinstance(x.details.get("gas_used"), int) and x.details["gas_used"] > 0 for x in records)
    print(f"PASS 8 gas_used present in all {len(records)} records")

    # Test 9: slash policy rules (no chain needed)
    assert slash_amount(0.93, 1000, CONFIRMED) == 0                          # second_signal defaults to False
    assert slash_amount(0.93, 1000, CONFIRMED, second_signal=True) == 600
    assert slash_amount(0.93, 1000, DetectionStatus.FLAGGED, second_signal=True) == 0
    assert slash_amount(0.93, 1000, DetectionStatus.CLEAN, second_signal=True) == 0
    assert slash_amount(0.30, 1000, CONFIRMED, second_signal=True) == 0
    print("PASS 9 slash policy")

    # Test 10: a turn kept by a rollback cannot be committed again in the new epoch (contract V21-03)
    s3 = str(uuid.uuid4())
    for t in range(4):
        records.append(chain.commit_checkpoint(s3, t, sha(f"kept turn {t}")))
    records.append(chain.report_compromise(s3, 3, 2, "test rollback to turn 2"))
    expect_revert(lambda: chain.commit_checkpoint(s3, 2, sha("rewritten turn 2")))   # at the rollback point
    expect_revert(lambda: chain.commit_checkpoint(s3, 0, sha("rewritten turn 0")))   # before it
    assert chain.get_checkpoint(s3, 2) == sha("kept turn 2")
    records.append(chain.commit_checkpoint(s3, 3, sha("re-run turn 3")))              # after it: allowed
    assert chain.get_checkpoint(s3, 3) == sha("re-run turn 3")
    print("PASS 10 kept checkpoints cannot be rewritten after a rollback")

    print("\nAll Component D tests passed.")


if __name__ == "__main__":
    main()
