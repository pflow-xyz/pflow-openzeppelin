#!/usr/bin/env python3
"""Fails unless lean/model.json describes exactly how each transition of the listed nets touches the model's places.
For every net: collect the arcs on `balances` / `totalSupply`, group by transition, and compare with the `move` / `mint` /
`burn` shapes lean/PflowOz/Token.lean proves things about. A transition that touches those places and is not listed (or
an arc that does not fit its kind) is an error: the Lean proof would then be about a different net."""
import json, pathlib, sys
root = pathlib.Path(__file__).resolve().parent.parent
model = json.loads((root / "lean/model.json").read_text())
places = set(model["places"]); bad = []
def expected(kind, m):
    if kind == "move": return {("balances", m["src"], m["v"], -1), ("balances", m["dst"], m["v"], +1)}
    if kind == "mint": return {("balances", m["dst"], m["v"], +1), ("totalSupply", None, m["v"], +1)}
    if kind == "burn": return {("balances", m["src"], m["v"], -1), ("totalSupply", None, m["v"], -1)}
for n in model["nets"]:
    sch = json.loads((root / f"nets/{n}.json").read_text())["schema"]
    acts = {a["id"] for a in sch["actions"]}; seen = {}
    for a in sch["arcs"]:
        for place, trans, sign in ((a["source"], a["target"], -1), (a["target"], a["source"], +1)):
            if place in places and trans in acts:
                keys = a.get("keys") or []
                if len(keys) > 1: bad.append(f"{n}: {a}: multi-key arc on {place}")
                seen.setdefault(trans, set()).add((place, keys[0] if keys else None, a["value"], sign))
    for t, got in seen.items():
        if t not in model["transitions"]: bad.append(f"{n}.{t}: touches {sorted(places)} but is not in lean/model.json: {sorted(map(str, got))}"); continue
        want = expected(model["transitions"][t]["kind"], model["transitions"][t])
        if got != want: bad.append(f"{n}.{t}: arcs {sorted(map(str, got))} != model {sorted(map(str, want))}")
    for t in model["transitions"]:
        if t in acts and t not in seen: bad.append(f"{n}.{t}: in the model but has no arc on {sorted(places)}")
if bad: sys.exit("check_lean_model: " + "\n  ".join(bad))
print(f"check_lean_model: {len(model['nets'])} nets match lean/model.json")
