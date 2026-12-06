"""
Web3.py wrapper. Each method sends one transaction to the contract,
waits for it to be mined, and returns a BlockchainEventRecord for Component E.
Works with a local Foundry Anvil node (or any other JSON-RPC node).
"""
import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from eth_account import Account
from web3 import Web3

from . import config
from .models import AgentState, BlockchainEventRecord, ChainEventType

ZERO_HASH = b"\x00" * 32


# ---------- small helpers -------------------------------------------------

def session_to_bytes32(session_id: str) -> bytes:
    """A UUID is 16 bytes; the contract wants 32, so pad with zeros on the left."""
    return uuid.UUID(session_id).bytes.rjust(32, b"\x00")


def hex_to_bytes32(hex_str: str) -> bytes:
    """Our hashes are 64 lowercase hex chars (no 0x). Contract wants 32 raw bytes."""
    if not isinstance(hex_str, str):
        raise TypeError("hash must be a hexadecimal string")
    h = hex_str[2:] if hex_str.startswith("0x") else hex_str
    if len(h) != 64 or any(char not in "0123456789abcdefABCDEF" for char in h):
        raise ValueError("hash must be exactly 64 hexadecimal characters")
    return bytes.fromhex(h)


def bytes32_to_hex(b: bytes) -> Optional[str]:
    """32 raw bytes -> 64 hex chars (no 0x). All-zero means 'nothing stored' -> None."""
    b = bytes(b)
    return None if b == ZERO_HASH else b.hex()


def tx_hash_str(tx_hash) -> str:
    """Always return '0x' + 64 hex chars, whatever web3 version gives us."""
    h = tx_hash.hex()
    return h if h.startswith("0x") else "0x" + h


def iso_utc(unix_seconds: int) -> str:
    dt = datetime.fromtimestamp(unix_seconds, tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def new_agent_address() -> str:
    """A brand-new wallet address. Use it so a test/demo never reuses an
    address that is already registered on the chain."""
    return Account.create().address


# ---------- the client ----------------------------------------------------

class ShrinkhalaChain:
    def __init__(self, rpc_url: str = None, deployment_file=None):
        self.w3 = Web3(Web3.HTTPProvider(rpc_url or config.rpc_url()))
        if not self.w3.is_connected():
            raise RuntimeError("Cannot reach the configured EVM node. Start the node and check RPC_URL.")
        path = deployment_file or config.deployment_file()
        with open(path) as f:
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
        if receipt.status != 1:
            raise RuntimeError(f"{event_name} transaction {tx_hash_str(tx_hash)} reverted")
        # Read the event emitted by the contract; do not assume it is present.
        decoded = getattr(self.contract.events, event_name)().process_receipt(receipt)
        if not decoded:
            raise RuntimeError(
                f"{event_name} transaction {tx_hash_str(tx_hash)} succeeded but emitted no matching event"
            )
        ev = decoded[0]["args"]
        block = self.w3.eth.get_block(receipt.blockNumber)
        details = details_fn(ev) if details_fn else {}
        details["gas_used"] = receipt.gasUsed        # needed for the gas report
        return BlockchainEventRecord(
            event_type=event_type,
            tx_hash=tx_hash_str(tx_hash),
            block_number=receipt.blockNumber,
            session_id=session_id,
            related_turn_id=turn_id,
            agent_address=agent_address,
            details=details,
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

    # 2. commitCheckpoint  (write-once per session/epoch/turn)
    def commit_checkpoint(self, session_id: str, turn_id: int, chain_hash: str):
        return self._send(
            self.contract.functions.commitCheckpoint(
                session_to_bytes32(session_id), turn_id, hex_to_bytes32(chain_hash)),
            "CheckpointCommitted", ChainEventType.CHECKPOINT_COMMITTED,
            session_id=session_id, turn_id=turn_id,
            details_fn=lambda e: {"chain_hash": chain_hash, "epoch": e["epoch"]},
        )

    # 3. reportCompromise  (also starts a new epoch so rolled-back turns can be re-run)
    def report_compromise(self, session_id: str, triggering_turn_id: int,
                          rollback_to_turn_id: int, reason: str, agent_address: str = None):
        return self._send(
            self.contract.functions.reportCompromise(
                session_to_bytes32(session_id), triggering_turn_id, rollback_to_turn_id, reason),
            "CompromiseReported", ChainEventType.COMPROMISE_REPORTED,
            session_id=session_id, turn_id=triggering_turn_id, agent_address=agent_address,
            details_fn=lambda e: {"rollback_to_turn_id": e["rollbackToTurnId"],
                                  "reason": e["reason"], "new_epoch": e["newEpoch"]},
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

    # ---- read-only helpers (no transaction, no gas) ----------------------

    def get_agent_state(self, agent_address: str) -> Optional[AgentState]:
        """authorized, stake and last_checkpoint for the frontend.
        Returns None if the agent was never registered."""
        addr = Web3.to_checksum_address(agent_address)
        _card, registered, authorized, stake, last_cp = self.contract.functions.agents(addr).call()
        if not registered:
            return None
        return AgentState(authorized=authorized, stake=stake,
                          last_checkpoint=bytes32_to_hex(last_cp))

    def get_agent_card_hash(self, agent_address: str) -> Optional[str]:
        """Return the registered Agent Card hash, or None for an unknown address."""
        addr = Web3.to_checksum_address(agent_address)
        card_hash, registered, _authorized, _stake, _last_cp = self.contract.functions.agents(addr).call()
        if not registered:
            return None
        return bytes(card_hash).hex()

    def get_stake(self, agent_address: str) -> int:
        state = self.get_agent_state(agent_address)
        return state.stake if state else 0

    def get_checkpoint(self, session_id: str, turn_id: int) -> Optional[str]:
        """The hash that is currently valid for this turn (None if none / rolled back)."""
        raw = self.contract.functions.getCheckpoint(session_to_bytes32(session_id), turn_id).call()
        return bytes32_to_hex(raw)
