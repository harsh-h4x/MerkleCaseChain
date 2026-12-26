"""Deterministic batch commitment, inclusion proofs and local three-replica simulation.

SHA-256 is an unkeyed commitment here, not authentication. A wholly replaced
chain can validate when no external trusted anchor is supplied.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
from typing import Any

MAX_BLOCKS = 64
MAX_RECORDS = 64
MAX_JSON = 1_000_000
ZERO = "0" * 64
DIGEST = re.compile(r"^[0-9a-f]{64}$")
RID = re.compile(r"^DEMO-[A-Z0-9-]{2,40}$")
KINDS = ("receipt", "review", "note")


class ValidationError(ValueError):
    """Malformed, inconsistent or out-of-bounds educational input."""


def fields(value: Any, keys: set[str], label: str) -> None:
    if not isinstance(value, dict) or set(value) != keys:
        raise ValidationError(f"{label}: unexpected or missing fields")


def digest(value: Any, label: str = "digest") -> str:
    if not isinstance(value, str) or not DIGEST.fullmatch(value):
        raise ValidationError(f"{label}: expected lowercase SHA-256 hexadecimal")
    return value


def bounded_int(value: Any, low: int, high: int, label: str) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValidationError(f"{label}: expected bounded integer")
    return value


def canonical_json(value: Any) -> bytes:
    """An explicitly specified subset: UTF-8, sorted keys, no whitespace."""
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValidationError("invalid canonical JSON value") from exc


def parse_json(data: str) -> Any:
    if not isinstance(data, str) or len(data) > MAX_JSON:
        raise ValidationError("JSON input exceeds character bound")
    try:
        if len(data.encode("utf-8")) > MAX_JSON:
            raise ValidationError("JSON input exceeds byte bound")
    except UnicodeEncodeError as exc:
        raise ValidationError("invalid Unicode input") from exc
    def unique(items):
        obj = {}
        for key, value in items:
            if key in obj:
                raise ValidationError("duplicate JSON property")
            obj[key] = value
        return obj
    def reject(_value):
        raise ValidationError("non-finite JSON value")
    try:
        return json.loads(data, object_pairs_hook=unique, parse_constant=reject)
    except (ValueError, RecursionError) as exc:
        if isinstance(exc, ValidationError):
            raise
        raise ValidationError("invalid JSON input") from exc


def _hash(domain: bytes, payload: bytes) -> str:
    return hashlib.sha256(domain + payload).hexdigest()


def record_digest(record: dict) -> str:
    fields(record, {"record_id", "kind", "evidence_sha256"}, "record")
    if not isinstance(record["record_id"], str) or not RID.fullmatch(record["record_id"]):
        raise ValidationError("record_id: synthetic DEMO identifier required")
    if record["kind"] not in KINDS:
        raise ValidationError("kind: unsupported")
    digest(record["evidence_sha256"], "evidence digest")
    return _hash(b"MCC\x00record\x00", canonical_json(record))


def _leaves(records: list[dict]) -> list[str]:
    if not isinstance(records, list) or not 1 <= len(records) <= MAX_RECORDS:
        raise ValidationError("record batch must have 1..64 records")
    result, seen = [], set()
    for rec in records:
        value = record_digest(rec)
        if rec["record_id"] in seen:
            raise ValidationError("duplicate record identifier")
        seen.add(rec["record_id"])
        result.append(value)
    return result


def _node(left: str, right: str) -> str:
    return _hash(b"MCC\x00node\x00", bytes.fromhex(left) + bytes.fromhex(right))


def _layer(values: list[str]) -> list[str]:
    return [_node(values[i], values[min(i + 1, len(values) - 1)]) for i in range(0, len(values), 2)]


def merkle_root(values: list[str]) -> str:
    if not isinstance(values, list) or not 1 <= len(values) <= MAX_RECORDS:
        raise ValidationError("invalid digest batch")
    layer = [digest(x) for x in values]
    while len(layer) > 1:
        layer = _layer(layer)
    return layer[0]


def header_hash(header: dict) -> str:
    fields(header, {"version", "height", "previous_hash", "merkle_root", "record_count", "batch_digest"}, "header")
    bounded_int(header["version"], 1, 1, "version")
    bounded_int(header["height"], 0, MAX_BLOCKS - 1, "height")
    bounded_int(header["record_count"], 1, MAX_RECORDS, "record_count")
    for key in ("previous_hash", "merkle_root", "batch_digest"):
        digest(header[key], key)
    return _hash(b"MCC\x00header\x00", canonical_json(header))


def _batch_digest(values: list[str]) -> str:
    return _hash(b"MCC\x00batch\x00", canonical_json(values))


def build_block(height: int, previous_hash: str, records: list[dict]) -> dict:
    bounded_int(height, 0, MAX_BLOCKS - 1, "height")
    digest(previous_hash, "previous_hash")
    if (height == 0) != (previous_hash == ZERO):
        raise ValidationError("genesis linkage invalid")
    leaves = _leaves(records)
    header = {
        "version": 1, "height": height, "previous_hash": previous_hash,
        "merkle_root": merkle_root(leaves), "record_count": len(leaves),
        "batch_digest": _batch_digest(leaves),
    }
    return {"header": header, "record_digests": leaves,
            "records": [dict(rec) for rec in records], "block_hash": header_hash(header)}


def verify_block(block: dict, height: int, previous_hash: str) -> str:
    fields(block, {"header", "record_digests", "records", "block_hash"}, "block")
    header_hash(block["header"])
    digest(block["block_hash"], "block hash")
    expected = build_block(height, previous_hash, block["records"])
    if block != expected:
        raise ValidationError("block commitment or linkage mismatch")
    return expected["block_hash"]


def verify_chain(blocks: list[dict], expected_tip: str | None = None) -> str:
    if not isinstance(blocks, list) or not 1 <= len(blocks) <= MAX_BLOCKS:
        raise ValidationError("chain must have 1..64 blocks")
    prior = ZERO
    seen: set[str] = set()
    for height, block in enumerate(blocks):
        prior = verify_block(block, height, prior)
        for rec in block["records"]:
            if rec["record_id"] in seen:
                raise ValidationError("duplicate record identifier across blocks")
            seen.add(rec["record_id"])
    if expected_tip is not None and not hmac.compare_digest(prior, digest(expected_tip, "expected tip")):
        raise ValidationError("expected tip mismatch")
    return prior


def inspect_chain(blocks: list[dict], expected_tip: str | None = None) -> dict:
    tip = verify_chain(blocks, expected_tip)
    return {"valid": True, "block_count": len(blocks),
            "record_count": sum(len(block["records"]) for block in blocks),
            "tip": tip, "external_tip_checked": expected_tip is not None,
            "limitation": "Internal consistency only; no authenticity or real distributed consensus."}


def make_proof(block: dict, index: int) -> dict:
    fields(block, {"header", "record_digests", "records", "block_hash"}, "block")
    header = block["header"]
    header_hash(header)
    verify_block(block, header["height"], header["previous_hash"])
    count = header["record_count"]
    bounded_int(index, 0, count - 1, "proof index")
    values = block["record_digests"][:]
    siblings = []
    pos = index
    while len(values) > 1:
        sib = pos - 1 if pos % 2 else min(pos + 1, len(values) - 1)
        siblings.append(values[sib])
        values = _layer(values)
        pos //= 2
    return {"leaf_count": count, "index": index, "record_digest": block["record_digests"][index],
            "siblings": siblings, "block_hash": block["block_hash"]}


def verify_proof(record: dict, proof: dict, header: dict, expected_block_hash: str) -> bool:
    """Check an inclusion commitment; expected_block_hash must be trusted separately."""
    fields(proof, {"leaf_count", "index", "record_digest", "siblings", "block_hash"}, "proof")
    actual_hash = header_hash(header)
    digest(expected_block_hash, "expected block hash")
    digest(proof["block_hash"], "proof block hash")
    if actual_hash != expected_block_hash or proof["block_hash"] != expected_block_hash:
        raise ValidationError("proof block anchor mismatch")
    count = bounded_int(proof["leaf_count"], 1, MAX_RECORDS, "leaf count")
    if count != header["record_count"]:
        raise ValidationError("leaf count differs from header")
    index = bounded_int(proof["index"], 0, count - 1, "proof index")
    siblings = proof["siblings"]
    if not isinstance(siblings, list) or len(siblings) > 6:
        raise ValidationError("invalid sibling list")
    value = record_digest(record)
    if digest(proof["record_digest"]) != value:
        raise ValidationError("proof record digest mismatch")
    pos, width, used = index, count, 0
    while width > 1:
        if used >= len(siblings):
            raise ValidationError("proof missing sibling")
        sibling = digest(siblings[used], "sibling")
        if pos % 2:
            value = _node(sibling, value)
        else:
            if pos == width - 1 and sibling != value:
                raise ValidationError("odd leaf must duplicate itself")
            value = _node(value, sibling)
        used += 1
        pos //= 2
        width = (width + 1) // 2
    if used != len(siblings):
        raise ValidationError("proof contains extra siblings")
    if value != header["merkle_root"]:
        raise ValidationError("Merkle root mismatch")
    return True


def simulate_majority(blocks: list[dict], candidates: list[dict]) -> dict:
    """Three local simulated votes. No network, signatures, protocol, or BFT claim.

    Each position is one simulated replica and provides a single candidate block
    or null (abstention). A malformed/nonextending candidate is an invalid vote.
    Two exactly equal valid canonical candidates can be selected; a conflicting
    candidate remains rejected. Existing input chain never mutates.
    """
    tip = verify_chain(blocks)
    if len(blocks) >= MAX_BLOCKS:
        raise ValidationError("chain capacity reached")
    if not isinstance(candidates, list) or len(candidates) != 3:
        raise ValidationError("three simulated replica positions required")
    ids = {r["record_id"] for b in blocks for r in b["records"]}
    votes = []
    by_value: dict[bytes, list[int]] = {}
    for pos, cand in enumerate(candidates):
        if cand is None:
            votes.append({"replica": pos + 1, "state": "abstain"})
            continue
        try:
            value = verify_block(cand, len(blocks), tip)
            if any(r["record_id"] in ids for r in cand["records"]):
                raise ValidationError("record identifier conflicts with chain")
            canon = canonical_json(cand)
        except ValidationError as exc:
            votes.append({"replica": pos + 1, "state": "invalid", "reason": str(exc)})
            continue
        votes.append({"replica": pos + 1, "state": "valid", "candidate_hash": value})
        by_value.setdefault(canon, []).append(pos)
    winner = next((indexes for indexes in by_value.values() if len(indexes) >= 2), None)
    if winner:
        for pos, item in enumerate(votes):
            if item["state"] == "valid":
                item["state"] = "accepted" if pos in winner else "conflicting"
        accepted = candidates[winner[0]]
        # Deep canonical copy; input state is not mutated or shared.
        return {"accepted": True, "votes": votes, "candidate": parse_json(canonical_json(accepted).decode()),
                "limitation": "Local exact-match vote simulation only; not distributed consensus."}
    for item in votes:
        if item["state"] == "valid":
            item["state"] = "not_selected"
    return {"accepted": False, "votes": votes, "candidate": None,
            "limitation": "Local exact-match vote simulation only; not distributed consensus."}


def demo_record(index: int, kind: str = "receipt") -> dict:
    bounded_int(index, 0, 999999, "demo index")
    return {"record_id": f"DEMO-R-{index:06d}", "kind": kind,
            "evidence_sha256": hashlib.sha256(f"fictional classroom artifact {index}".encode()).hexdigest()}


def demo_chain() -> list[dict]:
    first = build_block(0, ZERO, [demo_record(1), demo_record(2), demo_record(3)])
    second = build_block(1, first["block_hash"], [demo_record(4, "review"), demo_record(5, "note")])
    return [first, second]
