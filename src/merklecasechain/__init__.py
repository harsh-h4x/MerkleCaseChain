"""Offline teaching primitives, not an authenticated or distributed ledger."""
from .ledger import (
    ValidationError, build_block, demo_chain, inspect_chain, make_proof,
    record_digest, simulate_majority, verify_chain, verify_proof,
)

__version__ = "0.1.0"
__all__ = [
    "ValidationError", "build_block", "demo_chain", "inspect_chain", "make_proof",
    "record_digest", "simulate_majority", "verify_chain", "verify_proof",
]
