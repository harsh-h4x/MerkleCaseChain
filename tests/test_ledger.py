import copy
import unittest

from merklecasechain import (
    ValidationError, build_block, demo_chain, inspect_chain,
    make_proof, record_digest, simulate_majority, verify_chain, verify_proof,
)
from merklecasechain.ledger import ZERO, canonical_json, demo_record, parse_json


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.blocks = demo_chain()

    def test_deterministic_tip(self):
        self.assertEqual(verify_chain(self.blocks), "4f773c4db48805aa78ec9f883c930d17db0dd1f01bc34b98480df3b0374e84c0")
        self.assertEqual(canonical_json(self.blocks), canonical_json(demo_chain()))

    def test_record_key_order_irrelevant(self):
        record = demo_record(1)
        self.assertEqual(record_digest(record), record_digest(dict(reversed(list(record.items())))))

    def test_record_list_order_material(self):
        a = self.blocks[0]
        b = build_block(0, ZERO, list(reversed(a["records"])))
        self.assertNotEqual(a["header"]["merkle_root"], b["header"]["merkle_root"])
        self.assertNotEqual(a["header"]["batch_digest"], b["header"]["batch_digest"])
        self.assertNotEqual(a["block_hash"], b["block_hash"])

    def test_tampered_record_rejected(self):
        self.blocks[0]["records"][0]["kind"] = "note"
        with self.assertRaises(ValidationError):
            verify_chain(self.blocks)

    def test_tampered_header_rejected(self):
        self.blocks[0]["header"]["record_count"] += 1
        with self.assertRaises(ValidationError):
            verify_chain(self.blocks)

    def test_tampered_batch_digest_rejected(self):
        self.blocks[0]["header"]["batch_digest"] = "1" * 64
        with self.assertRaises(ValidationError):
            verify_chain(self.blocks)

    def test_tampered_explicit_digest_rejected(self):
        self.blocks[0]["record_digests"][0] = "1" * 64
        with self.assertRaises(ValidationError):
            verify_chain(self.blocks)

    def test_wrong_link_rejected(self):
        self.blocks[1]["header"]["previous_hash"] = "1" * 64
        with self.assertRaises(ValidationError):
            verify_chain(self.blocks)

    def test_wrong_anchor_rejected(self):
        with self.assertRaises(ValidationError):
            verify_chain(self.blocks, expected_tip="a" * 64)
        self.assertFalse(inspect_chain(self.blocks)["external_tip_checked"])
        self.assertTrue(inspect_chain(self.blocks, self.blocks[-1]["block_hash"])["external_tip_checked"])

    def test_rewritten_chain_without_anchor_can_validate(self):
        x = build_block(0, ZERO, [demo_record(41)])
        y = build_block(1, x["block_hash"], [demo_record(42)])
        self.assertIsInstance(verify_chain([x, y]), str)
        with self.assertRaises(ValidationError):
            verify_chain([x, y], self.blocks[-1]["block_hash"])

    def test_every_inclusion_proof(self):
        for block in self.blocks:
            for index, rec in enumerate(block["records"]):
                proof = make_proof(block, index)
                self.assertTrue(verify_proof(rec, proof, block["header"], block["block_hash"]))

    def test_odd_leaf_self_duplicate(self):
        block = self.blocks[0]
        p = make_proof(block, 2)
        self.assertEqual(p["siblings"][0], p["record_digest"])
        p["siblings"][0] = "1" * 64
        with self.assertRaisesRegex(ValidationError, "odd leaf"):
            verify_proof(block["records"][2], p, block["header"], block["block_hash"])

    def test_single_leaf_proof(self):
        b = build_block(0, ZERO, [demo_record(1)])
        p = make_proof(b, 0)
        self.assertEqual(p["siblings"], [])
        self.assertTrue(verify_proof(b["records"][0], p, b["header"], b["block_hash"]))

    def test_proof_wrong_index(self):
        b = self.blocks[0]
        p = make_proof(b, 1)
        p["index"] = 0
        with self.assertRaises(ValidationError):
            verify_proof(b["records"][1], p, b["header"], b["block_hash"])

    def test_proof_index_out_of_range(self):
        b = self.blocks[0]
        p = make_proof(b, 1)
        p["index"] = 3
        with self.assertRaises(ValidationError):
            verify_proof(b["records"][1], p, b["header"], b["block_hash"])

    def test_proof_count_tamper(self):
        b = self.blocks[0]
        p = make_proof(b, 1)
        p["leaf_count"] = 4
        with self.assertRaises(ValidationError):
            verify_proof(b["records"][1], p, b["header"], b["block_hash"])

    def test_proof_extra_and_short_siblings(self):
        b = self.blocks[0]
        for change in ("extra", "short"):
            p = make_proof(b, 1)
            if change == "extra":
                p["siblings"].append("1" * 64)
            else:
                p["siblings"].pop()
            with self.assertRaises(ValidationError):
                verify_proof(b["records"][1], p, b["header"], b["block_hash"])

    def test_proof_bad_sibling_type(self):
        b = self.blocks[0]
        p = make_proof(b, 0)
        p["siblings"][0] = 123
        with self.assertRaises(ValidationError):
            verify_proof(b["records"][0], p, b["header"], b["block_hash"])

    def test_wrong_record_and_block_anchor(self):
        a, b = self.blocks
        p = make_proof(a, 0)
        with self.assertRaises(ValidationError):
            verify_proof(a["records"][1], p, a["header"], a["block_hash"])
        with self.assertRaises(ValidationError):
            verify_proof(a["records"][0], p, a["header"], b["block_hash"])

    def test_duplicate_record_validation(self):
        with self.assertRaises(ValidationError):
            build_block(0, ZERO, [demo_record(1), demo_record(1)])
        duplicate = build_block(2, self.blocks[-1]["block_hash"], [demo_record(1)])
        with self.assertRaisesRegex(ValidationError, "across blocks"):
            verify_chain(self.blocks + [duplicate])

    def test_invalid_shapes_and_bounds(self):
        with self.assertRaises(ValidationError):
            verify_chain([])
        with self.assertRaises(ValidationError):
            verify_chain(self.blocks * 33)
        with self.assertRaises(ValidationError):
            build_block(0, ZERO, [demo_record(i) for i in range(65)])
        with self.assertRaises(ValidationError):
            build_block(True, ZERO, [demo_record(10)])
        with self.assertRaises(ValidationError):
            build_block(1, ZERO, [demo_record(10)])

    def test_record_restrictions(self):
        for patch in [{"record_id": "REAL-01"}, {"evidence_sha256": "z"*64}, {"kind": "transfer"}, {"note": "extra"}]:
            with self.assertRaises(ValidationError):
                record_digest({**demo_record(1), **patch})

    def test_json_duplicate_and_nonfinite(self):
        for x in ['{"x":1,"x":2}', '[NaN]', '[Infinity]', '"a' ]:
            with self.assertRaises(ValidationError):
                parse_json(x)

    def test_json_size_bound(self):
        with self.assertRaises(ValidationError):
            parse_json(" " * 1_000_001)

    def test_exact_majority_with_conflicting_replica(self):
        a = build_block(2, self.blocks[-1]["block_hash"], [demo_record(6)])
        b = build_block(2, self.blocks[-1]["block_hash"], [demo_record(7)])
        result = simulate_majority(self.blocks, [a, copy.deepcopy(a), b])
        self.assertTrue(result["accepted"])
        self.assertEqual([x["state"] for x in result["votes"]], ["accepted", "accepted", "conflicting"])
        self.assertEqual(result["candidate"], a)
        self.assertIsNot(result["candidate"], a)
        self.assertEqual(verify_chain(self.blocks + [result["candidate"]]), a["block_hash"])
        self.assertEqual(self.blocks, demo_chain())

    def test_conflict_without_majority_is_rejected(self):
        a = build_block(2, self.blocks[-1]["block_hash"], [demo_record(6)])
        b = build_block(2, self.blocks[-1]["block_hash"], [demo_record(7)])
        c = build_block(2, self.blocks[-1]["block_hash"], [demo_record(8)])
        self.assertFalse(simulate_majority(self.blocks, [a, b, c])["accepted"])
        self.assertFalse(simulate_majority(self.blocks, [a, b, None])["accepted"])

    def test_invalid_replica_cannot_vote(self):
        a = build_block(2, self.blocks[-1]["block_hash"], [demo_record(6)])
        bad = copy.deepcopy(a)
        bad["block_hash"] = "0" * 64
        result = simulate_majority(self.blocks, [a, bad, None])
        self.assertFalse(result["accepted"])
        self.assertEqual(result["votes"][1]["state"], "invalid")
        result = simulate_majority(self.blocks, [a, a, bad])
        self.assertTrue(result["accepted"])
        self.assertEqual(result["votes"][2]["state"], "invalid")

    def test_repeated_record_candidate_rejected(self):
        bad = build_block(2, self.blocks[-1]["block_hash"], [demo_record(1)])
        self.assertFalse(simulate_majority(self.blocks, [bad, bad, bad])["accepted"])

    def test_vote_count_fixed(self):
        with self.assertRaises(ValidationError):
            simulate_majority(self.blocks, [None, None])


if __name__ == "__main__":
    unittest.main()
