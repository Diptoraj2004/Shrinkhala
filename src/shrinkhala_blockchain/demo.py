"""
demo.py - the whole Component D story with plain-English explanations.
    python -m shrinkhala_blockchain.demo
Uses a brand-new agent wallet and session every run, so it never clashes with
self_test or with an earlier run.
"""
import argparse
import hashlib
import uuid

from .blockchain_client import ShrinkhalaChain, new_agent_address
from .models import DetectionStatus
from .slashing_policy import severity_percent, slash_amount


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def show(title, record):
    print(f"\n>>> {title}")
    print(f"    event_type   : {record.event_type.value}")
    print(f"    tx_hash      : {record.tx_hash}")
    print(f"    block_number : {record.block_number}")
    print(f"    details      : {record.details}")


def main():
    parser = argparse.ArgumentParser(description="Run the Component D blockchain walkthrough.")
    parser.add_argument(
        "--demo-second-signal",
        action="store_true",
        help="Use an explicitly simulated signal for teaching only; this is not independent corroboration.",
    )
    args = parser.parse_args()
    chain = ShrinkhalaChain()
    agent_3 = new_agent_address()               # fresh wallet, never registered before
    session = str(uuid.uuid4())                 # one swarm conversation

    print("=" * 60)
    print("SHRINKHALA - COMPONENT D DEMO")
    print("Session:", session)
    print("Agent 3 wallet:", agent_3)
    print("=" * 60)

    # STEP 1 - agent joins the swarm
    show("STEP 1: agent_3 registers (card hash saved, stake = 1000)",
         chain.register_agent(sha("agent_3 card: name=summarizer, skills=summarize"), agent_3))
    print("    state now    :", chain.get_agent_state(agent_3))

    # STEP 2 - turns 0..3 are clean, each chain hash is saved on-chain (write-once)
    for turn in range(4):
        rec = chain.commit_checkpoint(session, turn, sha(f"clean turn {turn}"))
        print(f"\n>>> STEP 2: checkpoint for turn {turn} saved in block {rec.block_number}")

    # STEP 3 - Component C finds an injection in turn 4
    confidence = 0.93
    status = DetectionStatus.CONFIRMED_INJECTION
    print(f"\n>>> STEP 3: Component C says turn 4 is {status.value}, confidence = {confidence}")
    show("         gateway reports the compromise (rollback to turn 2)",
         chain.report_compromise(session, 4, 2,
                                 f"Confirmed injection in agent_3 output, confidence {confidence}",
                                 agent_3))

    # STEP 3b - checkpoints cannot be changed, but re-run turns are stored after a rollback
    try:
        chain.commit_checkpoint(session, 2, sha("attacker rewrites turn 2"))
    except Exception as e:
        print("\n>>> STEP 3b: trying to overwrite turn 2 -> BLOCKED by the contract")
        print("    reason       :", str(e)[:90])
    print("    turn 2 hash still:", chain.get_checkpoint(session, 2)[:16], "...")
    print("    turn 3 after rollback (discarded):", chain.get_checkpoint(session, 3))
    rerun = chain.commit_checkpoint(session, 3, sha("re-run turn 3 (clean)"))
    print(f"    turn 3 re-run saved in epoch {rerun.details['epoch']}, block {rerun.block_number}")

    # STEP 4 - fail closed unless an explicit second signal is supplied.
    second = bool(args.demo_second_signal)
    stake_before = chain.get_stake(agent_3)
    amount = slash_amount(confidence, stake_before, status, second_signal=second)
    signal_label = "SIMULATED demo signal" if second else "not supplied"
    print(f"\n>>> STEP 4: confidence {confidence} -> severity {severity_percent(confidence)}% "
          f"of stake {stake_before} = {amount}  (second signal: {signal_label})")
    if amount > 0:
        show("         slash executed",
             chain.slash(agent_3, amount, f"Confirmed injection, confidence {confidence}"))
        print("    state now    :", chain.get_agent_state(agent_3))

        # STEP 5 - only an actually slashed agent is re-authorized after healing.
        show("STEP 5: agent_3 re-authorized at its clean turn-2 checkpoint",
             chain.reauthorize(agent_3, sha("clean turn 2")))
        print("    state now    :", chain.get_agent_state(agent_3))
    else:
        print("    fail-closed: no slash and no re-authorization without corroboration")

    # BONUS - cases where the policy refuses to slash
    stake = chain.get_stake(agent_3)
    print("\n>>> BONUS: cases with NO slash")
    print("    confidence 0.40, confirmed, signal flag :",
          slash_amount(0.40, stake, status, second_signal=True))
    print("    confidence 0.93, only FLAGGED           :",
          slash_amount(0.93, stake, DetectionStatus.FLAGGED, second_signal=True))
    print("    confidence 0.93, no second signal       :",
          slash_amount(0.93, stake, status))

    if args.demo_second_signal:
        print("\nDemo note: the slash path used a synthetic teaching signal, not independent evidence.")
    print("\nDemo finished. Each 'show' above is one BlockchainEventRecord handed to Component E.")


if __name__ == "__main__":
    main()
