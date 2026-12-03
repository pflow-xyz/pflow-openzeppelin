"""Shared pieces for authoring nets that pflow-rs does not ship (see tools/nets/*.py).

Every net here follows pflow-rs docs/standards.md: a set is a subtraction of the current value
(pinned by the guard) plus an addition of the new one; a conditional effect is a binding pinned by a
guard; time is a `clock` binding; what the net cannot compute (a hash, a callback result) is a binding."""
import json, pathlib

root = pathlib.Path(__file__).resolve().parents[2]
ZERO32 = "0x" + "00" * 32
UPSTREAM = "OpenZeppelin Contracts v5.1.0 (MIT), commit 69c8def5f222ff96f2b5beff05dfba996368aa79"

def keccak_role(name):
    # roles ids are keccak256(name); computed once with pysha3-free path: use the known OZ constants
    known = {
        "PROPOSER_ROLE": "0xb09aa5aeb3702cfd50b6b62bc4532604938f21248a27a1d5ca736082b6819cc1",
        "EXECUTOR_ROLE": "0xd8aa0f3194971a2a116679f7c2090f6939c8d4e01a2a8d7e41d55e5351469e63",
        "CANCELLER_ROLE": "0xfd643c72710c63c0180259aba6b2d05451e3591a24e58b62239378085726f783",
        "DEFAULT_ADMIN_ROLE": ZERO32,
    }
    return known[name]

def write(name, net):
    p = root / "nets" / f"{name}.json"
    p.write_text(json.dumps(net, indent=2, sort_keys=True) + "\n")
    print(f"nets/{name}.json: {len(net['schema']['states'])} places, {len(net['schema']['actions'])} transitions")

def err(id, *params):
    return {"id": id, "parameters": [{"name": n, "type": t} for n, t in params],
            "signature": f"{id}({','.join(t for _, t in params)})"}

def event(id, *params):
    return {"id": id, "parameters": [{"indexed": i, "name": n, "type": t} for n, t, i in params],
            "signature": f"{id}({','.join(t for _, t, _ in params)})"}
