"""Optional read-only stdio MCP server; supplied JSON strings only."""
from .ledger import ValidationError, fields, inspect_chain, parse_json, verify_proof


def create_server():
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise RuntimeError("Install the optional 'mcp' extra.") from exc
    server = FastMCP("MerkleCaseChain")

    @server.tool()
    def inspect_evidence_chain(request_json: str) -> dict:
        """Check bounded supplied synthetic blocks and optionally an expected tip. No file or network access."""
        try:
            obj = parse_json(request_json)
            fields(obj, {"blocks", "expected_tip"}, "inspect request")
            return inspect_chain(obj["blocks"], obj["expected_tip"])
        except ValidationError as exc:
            return {"valid": False, "error": str(exc)}

    @server.tool()
    def verify_inclusion_proof(request_json: str) -> dict:
        """Verify a supplied synthetic record commitment against a header and separately trusted block hash."""
        try:
            obj = parse_json(request_json)
            fields(obj, {"record", "proof", "header", "expected_block_hash"}, "proof request")
            ok = verify_proof(obj["record"], obj["proof"], obj["header"], obj["expected_block_hash"])
            return {"valid": ok, "limitation": "Inclusion consistency only; no authentication."}
        except ValidationError as exc:
            return {"valid": False, "error": str(exc)}

    return server


def main():
    create_server().run(transport="stdio")


if __name__ == "__main__":
    main()
