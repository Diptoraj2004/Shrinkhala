"""
Component D self-test (Section 4 of the contract). Needs only Ganache + deploy.py run first.
Run:  python 2_self_test.py
"""
import re
import uuid
import hashlib

from blockchain_client import ShrinkhalaChain
from models import ChainEventType
from slashing_policy import slash_amount

TX_RE = re.compile(r"^0x[0-9a-f]{64}$")

chain = ShrinkhalaChain()
agent = chain.w3.eth.accounts[1]                     # a dummy agent wallet
card_hash = hashlib.sha256(b"dummy agent card").hexdigest()
session = str(uuid.uuid4())

# Test 1: registerAgent
r = chain.register_agent(card_hash, agent)
assert r.event_type == ChainEventType.AGENT_REGISTERED
assert TX_RE.match(r.tx_hash), r.tx_hash
assert r.session_id is None
print("PASS registerAgent ->", r.tx_hash[:12], "block", r.block_number)

# Test 2: commitCheckpoint
c = chain.commit_checkpoint(session, 2, hashlib.sha256(b"turn 2").hexdigest())
assert c.event_type == ChainEventType.CHECKPOINT_COMMITTED and c.related_turn_id == 2
print("PASS commitCheckpoint")

# Test 3: reportCompromise then slash, block numbers must go up
comp = chain.report_compromise(session, 4, 2, "Confirmed injection, confidence 0.93", agent)
amount = slash_amount(0.93, chain.get_stake(agent))      # 60% of 1000 = 600
sl = chain.slash(agent, amount, "Confirmed injection, confidence 0.93")
assert comp.event_type == ChainEventType.COMPROMISE_REPORTED
assert comp.details["rollback_to_turn_id"] == 2
assert sl.event_type == ChainEventType.SLASHED and sl.details["amount"] == 600
assert sl.block_number > comp.block_number
print("PASS reportCompromise + slash, blocks", comp.block_number, "<", sl.block_number)

# Test 4: reauthorize after healing
re_ = chain.reauthorize(agent, hashlib.sha256(b"turn 2").hexdigest())
assert re_.event_type == ChainEventType.REAUTHORIZED
print("PASS reauthorize")

# Test 5: slash never goes below zero
big = chain.slash(agent, 10**6, "overflow check")
assert big.details["remaining_stake"] == 0
print("PASS slash capped at remaining stake")

print("\nAll Component D tests passed.")
