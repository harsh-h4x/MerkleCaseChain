"""Read bounded JSON from stdin only; emit deterministic JSON to stdout."""
import argparse
import json
import sys

from .ledger import (
    MAX_JSON, ValidationError, demo_chain, fields, inspect_chain,
    make_proof, parse_json, simulate_majority, verify_proof,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("demo", "inspect", "proof", "verify-proof", "simulate-vote"))
    args = parser.parse_args()
    try:
        if args.command == "demo":
            result = demo_chain()
        else:
            data = sys.stdin.buffer.read(MAX_JSON + 1)
            if len(data) > MAX_JSON:
                raise ValidationError("JSON input exceeds byte bound")
            obj = parse_json(data.decode("utf-8"))
            if args.command == "inspect":
                fields(obj, {"blocks", "expected_tip"}, "inspect request")
                result = inspect_chain(obj["blocks"], obj["expected_tip"])
            elif args.command == "proof":
                fields(obj, {"block", "index"}, "proof request")
                result = make_proof(obj["block"], obj["index"])
            elif args.command == "verify-proof":
                fields(obj, {"record", "proof", "header", "expected_block_hash"}, "verify request")
                result = {"valid": verify_proof(obj["record"], obj["proof"], obj["header"], obj["expected_block_hash"])}
            else:
                fields(obj, {"blocks", "candidates"}, "vote request")
                result = simulate_majority(obj["blocks"], obj["candidates"])
        print(json.dumps(result, sort_keys=True, indent=2))
        return 0
    except (ValidationError, UnicodeDecodeError) as exc:
        print(json.dumps({"valid": False, "error": str(exc)}, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
