# MerkleCaseChain

**Offline educational evidence batch ledger · Python library, CLI and optional read-only MCP.**

A small runnable reference for learning commitments and permissioned-ledger concepts, using fictional records only. It makes deterministic hash-linked blocks, explicit ordered batch digests, Merkle inclusion proofs, and an in-process simulation of three replica votes on a candidate. It is not a real network blockchain, decentralized ledger, production evidence system, or financial protocol.

Repository: [harsh-h4x/MerkleCaseChain](https://github.com/harsh-h4x/MerkleCaseChain) · MIT licensed.

## Quick start

Python 3.10+; the core library has no runtime dependencies. Install the locally built wheel or from a checkout:

```
python -m pip install .
merklecasechain demo
python docs/demo.py
PYTHONPATH=src python -m unittest discover -s tests -v
```

The library is designed for bounded synthetic classroom fixtures. No cloud service, wallet, private key, mining, token, payment, peer connection, network protocol, or chain access is provided.

## API

```python
from merklecasechain import (
    demo_chain, build_block, inspect_chain,
    make_proof, verify_proof, simulate_majority
)
from merklecasechain.ledger import demo_record

blocks = demo_chain()
tip = blocks[-1]["block_hash"]
print(inspect_chain(blocks, expected_tip=tip))

# Independently check each proof using a separately trusted block hash.
block = blocks[0]
proof = make_proof(block, 2)
assert verify_proof(block["records"][2], proof, block["header"], block["block_hash"])

candidate = build_block(2, tip, [demo_record(6)])
different = build_block(2, tip, [demo_record(7)])
vote = simulate_majority(blocks, [candidate, candidate, different])
assert vote["accepted"]
assert vote["votes"][2]["state"] == "conflicting"
assert inspect_chain(blocks + [vote["candidate"]])["valid"]
```

For teaching only, the expected tip in this example is obtained from a freshly generated local demo. In real trust contexts, an expected hash must be independently trusted; deriving it from the same untrusted input adds no authenticity.

## CLI

All commands except `demo` read exactly one bounded JSON value from **stdin** and print JSON. Malformed input exits 2. The format is deliberate and strict; no hidden filesystem reads or writes.

| Command | Input object (exact fields) |
| --- | --- |
| demo | None; writes a 2-block fictional fixture |
| inspect | blocks, expected_tip (nullable) |
| proof | block, index |
| verify-proof | record, proof, header, expected_block_hash |
| simulate-vote | blocks, candidates (three blocks/null positions) |

The bundled example request files are intended for shell redirection, e.g. `merklecasechain inspect < fixtures/inspect-request.json` and `merklecasechain verify-proof < fixtures/verify-proof-request.json`. The CLI does not execute input strings.

## Optional read-only MCP

```
python -m pip install ".[mcp]"
merklecasechain-mcp
```

The stdio process provides **exactly two** read-only tools:

- `inspect_evidence_chain(request_json: str)`: verify supplied synthetic blocks and optional independently trusted expected tip.
- `verify_inclusion_proof(request_json: str)`: verify a supplied record commitment against the supplied header and expected block hash.

Example local MCP client configuration (use the installed executable path on your own machine):
```json
{
  "mcpServers": {
    "merklecasechain": {
      "command": "merklecasechain-mcp",
      "args": []
    }
  }
}
```

No tools ingest live hosts, read arbitrary files, mutate ledgers, submit transactions or make network calls. Each input uses the same 1 MB / 64-block / 64-record-per-block / 6-sibling bound as the CLI. See `docs/smoke_mcp.py` for a real client smoke test.

## Architecture

```mermaid
flowchart LR
    A[Fictional evidence digest records] --> B[Strict schema + canonical JSON]
    B --> C[Ordered record hashes]
    C --> D[Merkle batch root]
    C --> E[Ordered batch digest]
    D --> F[Header: height, prior hash, root, count, batch digest]
    E --> F
    F --> G[Header hash]
    H[Three local candidate positions] --> I[Verify against current tip]
    I --> J[Exact candidate equality; select at least two]
    K[Supplied proof + expected block hash] --> L[Read-only inclusion consistency check]
```

Records use a synthetic `DEMO-...` identifier, an allowed classroom kind and a pre-supplied fictional SHA-256 evidence digest. Canonical JSON is a defined small Python subset: UTF-8, ASCII-escaped strings, sorted object keys, no whitespace, no non-finite values. This is not a claim of general cross-language canonical JSON standardization.

SHA-256 input domains distinguish record, internal node, ordered batch and header commitments. A Merkle tree pairs neighboring values; an unmatched odd last value is duplicated. The proof includes leaf count, index, record digest, sibling path and block hash. The verifier derives left/right orientation from the index, checks the odd-duplication rule and exact proof depth, then checks the committed root. The caller must independently know/trust the expected block hash to use it as an anchor.

Each batch carries explicit record digests, Merkle root, record count, ordered digest-list commitment, and a header including prior hash. Chain verification recomputes all of these and enforces contiguous heights and unique synthetic identifiers. It rejects malformed or conflicting candidates. The simulated vote checks each local replica's one vote and returns the candidate only if at least two valid votes are byte-equivalent canonical JSON; a distinct third candidate is rejected. No state is committed automatically.

## Boundaries and threat model

This is **not consensus**, even in the presence of one conflicting vote. It assumes exactly three local positions, no network, no persistent nodes, no concurrent writes, no clock, no authentication, no identities, no Byzantine protocol or fault-tolerance guarantees. An entirely rewritten, internally consistent chain validates absent an independently trusted external anchor. Hashes and proof verification do not establish authorship, evidence origin, custody, time or factual truth. The inclusion verifier commits to a record in one header; complete batch and chain validation are separate operations. Neither the API nor MCP proves any real investigator or record exists.

No real incident evidence, personal information, financial protocol, wallet/key management, execution engine, server RPC, live blockchain, third-party system access or security certification. Use only the sample or similarly fictional records. Standard library tests cover deterministic output, altered data, links and proofs, invalid input and the exact-match local voting model. Do not deploy as a production ledger.

The source bundle includes local artifacts and test transcripts. Public registry availability is not asserted. Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and the [MIT license](LICENSE).
