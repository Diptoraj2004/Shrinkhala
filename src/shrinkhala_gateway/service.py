"""Compatibility import for the canonical Component B gateway.

The former service module kept a second incompatible chain implementation.
These names now delegate to chain.py so imports cannot create split state.
"""
from .chain import compute_link_hash, get_chain, ingest_turn, truncate_chain, verify_chain

__all__ = ["compute_link_hash", "get_chain", "ingest_turn", "truncate_chain", "verify_chain"]
