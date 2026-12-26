"""Real stdio MCP smoke test against installed SDK and package."""
import asyncio
import copy
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from merklecasechain import demo_chain, make_proof


async def run():
    params=StdioServerParameters(command=sys.executable, args=["-m", "merklecasechain.mcp_server"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tl=await session.list_tools()
            names=sorted(t.name for t in tl.tools)
            assert names == ["inspect_evidence_chain","verify_inclusion_proof"], names
            print("MCP tools:", ", ".join(names))
            blocks=demo_chain()
            b=blocks[0]
            proof=make_proof(b, 2)
            calls = [
                ("inspect_evidence_chain", {"blocks":blocks, "expected_tip":blocks[-1]["block_hash"]}, True),
                ("verify_inclusion_proof", {"record":b["records"][2],"proof":proof,"header":b["header"],"expected_block_hash":b["block_hash"]}, True),
            ]
            bad=copy.deepcopy(blocks)
            bad[1]["records"][0]["kind"]="note"
            calls.append(("inspect_evidence_chain",{"blocks":bad,"expected_tip":None},False))
            badproof=copy.deepcopy(proof)
            badproof["siblings"][0]="a"*64
            calls.append(("verify_inclusion_proof",{"record":b["records"][2],"proof":badproof,"header":b["header"],"expected_block_hash":b["block_hash"]},False))
            for name, request, expected in calls:
                result=await session.call_tool(name, {"request_json":json.dumps(request)})
                assert not result.isError, result
                out=result.structuredContent or json.loads(result.content[0].text)
                assert out["valid"] is expected, out
                print(name, json.dumps(out,sort_keys=True))
            result=await session.call_tool("inspect_evidence_chain", {"request_json":'{"x":1,"x":2}'})
            out=result.structuredContent or json.loads(result.content[0].text)
            assert out["valid"] is False
            print("duplicate-property rejection:",out)
            print("5/5 real MCP stdio calls verified")


if __name__ == "__main__":
    asyncio.run(run())
