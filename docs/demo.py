"""Report on fictional fixture commitments and local replica voting."""
import json
from merklecasechain import (
    build_block, demo_chain, inspect_chain, make_proof, simulate_majority, verify_proof
)
from merklecasechain.ledger import demo_record

def emit(label, value):
    print(label, json.dumps(value,sort_keys=True))

blocks=demo_chain()
b=blocks[0]
p=make_proof(b,2)
new=build_block(2,blocks[-1]["block_hash"],[demo_record(6)])
other=build_block(2,blocks[-1]["block_hash"],[demo_record(7)])
emit("inspect",inspect_chain(blocks,blocks[-1]["block_hash"]))
emit("odd-leaf proof",p)
emit("verify",verify_proof(b["records"][2],p,b["header"],b["block_hash"]))
vote=simulate_majority(blocks,[new,new,other])
emit("local majority",{"accepted":vote["accepted"],"votes":vote["votes"],"limitation":vote["limitation"]})
emit("selected chain",inspect_chain(blocks+[vote["candidate"]]))
vote=simulate_majority(blocks,[new,other,None])
emit("no majority",{"accepted":vote["accepted"],"votes":vote["votes"],"limitation":vote["limitation"]})
