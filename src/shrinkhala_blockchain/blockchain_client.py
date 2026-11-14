"""
Web3.py wrapper. Each method sends one transaction to the contract,
waits for it to be mined, and returns a BlockchainEventRecord for Component E.
"""
import json
import uuid
from datetime import datetime, timezone

from web3 import Web3

from models import BlockchainEventRecord, ChainEventType


# ---------- small helpers -------------------------------------------------

def session_to_bytes32(session_id: str) -> bytes:
    """A UUID is 16 bytes; the contract wants 32, so pad with zeros on the left."""
    return uuid.UUID(session_id).bytes.rjust(32, b"\x00")


def bytes32_to_session(b: bytes) -> str:
    return str(uuid.UUID(bytes=bytes(b)[-16:]))


def hex_to_bytes32(hex_str: str) -> bytes:
    """Our hashes are 64 lowercase hex chars (no 0x). Contract wants 32 raw bytes."""
    h = hex_str[2:] if hex_str.startswith("0x") else hex_str
    assert len(h) == 64, "hash must be 64 hex chars"
    return bytes.fromhex(h)


def tx_hash_str(tx_hash) -> str:
    """Always return '0x' + 64 hex chars, whatever web3 version gives us."""
    h = tx_hash.hex()
    return h if h.startswith("0x") else "0x" + h


def iso_utc(unix_seconds: int) -> str:
    dt = datetime.fromtimestamp(unix_seconds, tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


# ---------- the client ----------------------------------------------------

class ShrinkhalaChain:
    def __init__(self, rpc_url="http://127.0.0.1:8545", deployment_file="deployment.json"):
        self.w3 = Web3(Web3.HTTPProvider(rpc_url))
        assert self.w3.is_connected(), "Cannot reach Ganache. Is it running?"
        with open(deployment_file) as f:
            info = json.load(f)
        self.contract = self.w3.eth.contract(
            address=Web3.to_checksum_address(info["address"]), abi=info["abi"]
        )
        self.gateway = self.w3.eth.accounts[0]   # the deployer = the gateway

    # one place that sends a transaction and builds the record
    def _send(self, fn, event_name, event_type, *, session_id=None, turn_id=None,
              agent_address=None, details_fn=None) -> BlockchainEventRecord:
        tx_hash = fn.transact({"from": self.gateway})
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)
        assert receipt.status == 1, "transaction reverted"
        # read the event the contract emitted, to get the real values
        ev = getattr(self.contract.events, event_name)().process_receipt(receipt)[0]["args"]
        block = self.w3.eth.get_block(receipt.blockNumber)
        return BlockchainEventRecord(
            event_type=event_type,
            tx_hash=tx_hash_str(tx_hash),
            block_number=receipt.blockNumber,
            session_id=session_id,
            related_turn_id=turn_id,
            agent_address=agent_address,
            details=details_fn(ev) if details_fn else {},
            timestamp=iso_utc(block["timestamp"]),
        )

    # 1. registerAgent
    def register_agent(self, agent_card_hash: str, agent_address: str):
        addr = Web3.to_checksum_address(agent_address)
        return self._send(
            self.contract.functions.registerAgent(hex_to_bytes32(agent_card_hash), addr),
            "AgentRegistered", ChainEventType.AGENT_REGISTERED, agent_address=addr,
            details_fn=lambda e: {"agent_card_hash": agent_card_hash, "initial_stake": e["stake"]},
        )

    # 2. commitCheckpoint
    def commit_checkpoint(self, session_id: str, turn_id: int, chain_hash: str):
        return self._send(
            self.contract.functions.commitCheckpoint(
                session_to_bytes32(session_id), turn_id, hex_to_bytes32(chain_hash)),
            "CheckpointCommitted", ChainEventType.CHECKPOINT_COMMITTED,
            session_id=session_id, turn_id=turn_id,
            details_fn=lambda e: {"chain_hash": chain_hash},
        )

    # 3. reportCompromise
    def report_compromise(self, session_id: str, triggering_turn_id: int,
                          rollback_to_turn_id: int, reason: str, agent_address: str = None):
        return self._send(
            self.contract.functions.reportCompromise(
                session_to_bytes32(session_id), triggering_turn_id, rollback_to_turn_id, reason),
            "CompromiseReported", ChainEventType.COMPROMISE_REPORTED,
            session_id=session_id, turn_id=triggering_turn_id, agent_address=agent_address,
            details_fn=lambda e: {"rollback_to_turn_id": e["rollbackToTurnId"], "reason": e["reason"]},
        )

    # 4. reauthorize
    def reauthorize(self, agent_address: str, new_checkpoint_hash: str):
        addr = Web3.to_checksum_address(agent_address)
        return self._send(
            self.contract.functions.reauthorize(addr, hex_to_bytes32(new_checkpoint_hash)),
            "Reauthorized", ChainEventType.REAUTHORIZED, agent_address=addr,
            details_fn=lambda e: {"new_checkpoint_hash": new_checkpoint_hash},
        )

    # 5. slash
    def slash(self, agent_address: str, amount: int, reason: str):
        addr = Web3.to_checksum_address(agent_address)
        return self._send(
            self.contract.functions.slash(addr, amount, reason),
            "Slashed", ChainEventType.SLASHED, agent_address=addr,
            details_fn=lambda e: {"amount": e["amount"], "remaining_stake": e["remainingStake"],
                                  "reason": e["reason"]},
        )

    # read-only helper so we can pick a slash amount
    def get_stake(self, agent_address: str) -> int:
        return self.contract.functions.agents(Web3.to_checksum_address(agent_address)).call()[3]
