"""
demo.py - runs the whole Component D story and explains each step in plain English.
Run (Ganache running, deploy.py already done):   python 3_demo.py
"""
import uuid
import hashlib

from blockchain_client import ShrinkhalaChain
from slashing_policy import slash_amount, severity_percent


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def show(title, record):
    print(f"\n>>> {title}")
    print(f"    event_type   : {record.event_type.value}")
    print(f"    tx_hash      : {record.tx_hash}")
    print(f"    block_number : {record.block_number}")
    print(f"    details      : {record.details}")


chain = ShrinkhalaChain()
agent_3 = chain.w3.eth.accounts[1]          # pretend this wallet belongs to agent_3
session = str(uuid.uuid4())                 # one swarm conversation

print("=" * 60)
print("SHRINKHALA - COMPONENT D DEMO")
print("Session:", session)
print("Agent 3 wallet:", agent_3)
print("=" * 60)

# STEP 1 - agent joins the swarm
card_hash = sha("agent_3 card: name=summarizer, skills=summarize")
show("STEP 1: agent_3 registers (card hash saved, stake = 1000)",
     chain.register_agent(card_hash, agent_3))
print("    stake now    :", chain.get_stake(agent_3))

# STEP 2 - turns 0..3 are clean, each chain hash is saved on-chain
for turn in range(4):
    rec = chain.commit_checkpoint(session, turn, sha(f"clean turn {turn}"))
    print(f"\n>>> STEP 2: checkpoint for turn {turn} saved in block {rec.block_number}")

# STEP 3 - Component C finds an injection in turn 4
confidence = 0.93
print(f"\n>>> STEP 3: Component C says turn 4 is injected, confidence = {confidence}")
show("         gateway reports the compromise (rollback to turn 2)",
     chain.report_compromise(session, 4, 2,
                             f"Confirmed injection in agent_3 output, confidence {confidence}",
                             agent_3))

# STEP 4 - slash: amount depends on confidence (our contribution)
stake_before = chain.get_stake(agent_3)
amount = slash_amount(confidence, stake_before)
print(f"\n>>> STEP 4: confidence {confidence} -> severity {severity_percent(confidence)}% "
      f"of stake {stake_before} = {amount}")
show("         slash executed",
     chain.slash(agent_3, amount, f"Confirmed injection, confidence {confidence}"))
print("    stake now    :", chain.get_stake(agent_3))

# STEP 5 - agent healed (rolled back to turn 2), so it is allowed to work again
show("STEP 5: agent_3 re-authorized at its clean turn-2 checkpoint",
     chain.reauthorize(agent_3, sha("clean turn 2")))

# BONUS - same attack but low confidence: policy refuses to slash
print("\n>>> BONUS: what if confidence were only 0.40?")
print("    slash amount =", slash_amount(0.40, chain.get_stake(agent_3)),
      "(too unsure, no irreversible penalty)")

print("\nDemo finished. Each 'show' above is one BlockchainEventRecord handed to Component E.")
