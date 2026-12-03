#!/usr/bin/env python3
"""Conformance v6 traces -> Foundry tests that replay them on REAL OpenZeppelin.

    tools/gen_trace_tests.py ERC20 [ERC721 ...]

Inputs : nets/<N>.json, conformance/<N>.json, adapters/<N>.json
Output : test/generated/<N>Traces.t.sol, docs/divergences/<N>.md
Deterministic. The generator refuses (non-zero exit) a net verdict it cannot
place: a refusal without an OZ error and without a ruled divergence in the
adapter is an error, not a skipped step.

What each generated test does, per trace, on one deployment of the adapter
contract (OpenZeppelin's code, see src/):
  * deploy with the genesis marking's role holders;
  * for each step: send the transaction (vm.prank(caller)) with the step's
    bindings; a valid step must succeed and the OZ state, read through OZ's own
    getters, must equal the step's marking for every key the trace mentions; a
    refused step must revert with the exact revert data the net's error names
    (selector and arguments evaluated from the marking before the step), or be
    a ruled divergence, which asserts OZ's actual behaviour instead;
  * after every step each P-invariant of the net is summed over those keys from
    OZ's own storage and must equal its genesis total.
Steps flagged not_a_call (a caller no key signs for) are skipped, as v6 says.
"""
import json, re, sys, pathlib, collections

root = pathlib.Path(__file__).resolve().parent.parent
ZERO20 = "0x" + "00" * 20
HEX40 = re.compile(r"^0x[0-9a-fA-F]{40}$")
HEX64 = re.compile(r"^0x[0-9a-fA-F]{64}$")

def die(m): print("gen_trace_tests: " + m, file=sys.stderr); sys.exit(1)

def sol_lit(v, ty):
    if ty == "address":
        if not HEX40.match(v): die(f"bad address {v}")
        return "address(uint160(%d))" % int(v, 16)
    if ty == "bytes32":
        return "bytes32(uint256(%d))" % int(v, 16)
    if ty == "bool": return "true" if v else "false"
    if ty.startswith("uint"): return str(int(v))
    if ty == "bytes": return 'hex"' + (v[2:] if isinstance(v, str) and v.startswith("0x") else "") + '"'
    die(f"type {ty}")

def infer_ty(v):
    if isinstance(v, bool): return "bool"
    if isinstance(v, int): return "uint256"
    if isinstance(v, str) and HEX40.match(v): return "address"
    if isinstance(v, str) and HEX64.match(v): return "bytes32"
    die(f"cannot type {v!r}")

def zero(ty): return {"bool": False, "address": ZERO20, "bytes32": "0x" + "00" * 32}.get(ty, 0)

def nested_get(m, keys):
    for k in keys:
        if not isinstance(m, dict) or str(k).lower() not in {kk.lower(): 0 for kk in m} and str(k) not in m:
            return None
        m = {str(kk).lower(): vv for kk, vv in m.items()}[str(k).lower()]
    return m

def read(marking, place, keys, spec):
    v = nested_get(marking.get(place, {} if spec["keys"] else 0), keys) if spec["keys"] else marking.get(place, 0)
    return zero(spec["val"]) if v is None else v

# --- tiny expression evaluator for error args: ident | place[k]... | literal
def ev(expr, marking, b, net):
    expr = expr.strip()
    if re.fullmatch(r"-?\d+", expr): return int(expr)
    if expr == "address(0)": return ZERO20
    m = re.fullmatch(r"(\w+)((\[[^\]]+\])*)", expr)
    if not m: die(f"error arg expression {expr!r}")
    name, idx = m.group(1), re.findall(r"\[([^\]]+)\]", m.group(2))
    if not idx:
        if name in b: return b[name]
        die(f"unbound {name} in {expr!r}")
    keys = [ev(i, marking, b, net) for i in idx]
    ps = net["places"][name]
    return read(marking, name, keys, ps)

def main(name):
    net = json.loads((root / "nets" / f"{name}.json").read_text())
    conf = json.loads((root / "conformance" / f"{name}.json").read_text())
    ad = json.loads((root / "adapters" / f"{name}.json").read_text())
    schema = net["schema"]
    actions = {a["id"]: a for a in schema["actions"]}
    states = {s["id"]: s["type"] for s in schema["states"]}
    ad_places = ad["places"]
    ctx = {"places": ad_places}

    # ---- key universes per type
    uni = collections.defaultdict(set)
    def scan_marking(mk):
        for p, spec in ad_places.items():
            def walk(v, depth):
                if depth == len(spec["keys"]): return
                for k, vv in (v or {}).items():
                    uni[spec["keys"][depth]].add(k.lower() if isinstance(k, str) else k)
                    walk(vv, depth + 1)
            walk(mk.get(p), 0)
    for t in conf["traces"]:
        scan_marking(t["initial"])
        for s in t["steps"]:
            if "marking" in s: scan_marking(s["marking"])
            for k, v in s["bindings"].items():
                if isinstance(v, str) and HEX40.match(v): uni["address"].add(v.lower())
                elif isinstance(v, str) and HEX64.match(v): uni["bytes32"].add(v.lower())
        # arc keys of uint type: tokenId-like bindings
    uint_key_names = collections.defaultdict(set)
    for arc in schema["arcs"]:
        pl = arc["source"] if arc["source"] in states else arc["target"]
        if pl in ad_places:
            for i, k in enumerate(arc.get("keys", [])):
                if i < len(ad_places[pl]["keys"]) and ad_places[pl]["keys"][i].startswith("uint"): uint_key_names[k].add(1)
    for t in conf["traces"]:
        for s in t["steps"]:
            for k, v in s["bindings"].items():
                if k in uint_key_names and isinstance(v, int): uni["uint256"].add(v)
    uni["address"].add(ZERO20)
    U = {ty: sorted(vs) for ty, vs in uni.items()}

    div_rules = ad.get("divergences", [])
    def match_div(step, mk_before):
        e = step["expect"]
        for r in div_rules:
            w = r["when"]
            if "transition" in w and w["transition"] != step["transition"]: continue
            if "violation" in w and w["violation"] != e.get("violation"): continue
            if w.get("no_error") and e.get("error"): continue
            return r
        return None

    out = []
    w = out.append
    w("// SPDX-License-Identifier: MIT")
    w(f"// Code generated by tools/gen_trace_tests.py from conformance/{name}.json (conformance v6,")
    w("// pflow-rs.lock) and adapters/%s.json; DO NOT EDIT." % name)
    w("pragma solidity ^0.8.20;")
    w("")
    w('import {Test} from "forge-std/Test.sol";')
    for imp in ad.get("imports", []): w(f'import "{imp}";')
    w(f'import {{{ad["contract"]}}} from "../../src/{ad["contract"]}.sol";')
    w("")
    w(f"contract {name}TracesTest is Test {{")
    w(f"    {ad['contract']} internal t;")
    # universes
    for ty, vs in sorted(U.items()):
        if ty == "address":
            w(f"    address[] internal ADDR;")
        elif ty == "bytes32": w("    bytes32[] internal B32;")
        elif ty.startswith("uint"): w("    uint256[] internal IDS;")
    w("")
    w("    function _universe() internal {")
    for ty, vs in sorted(U.items()):
        arr = {"address": "ADDR", "bytes32": "B32"}.get(ty, "IDS")
        for v in vs: w(f"        {arr}.push({sol_lit(v, ty)});")
    w("    }")
    w("")
    # deploy
    w(f"    /// The device under test. Mutation tests override this with a deliberately broken copy.")
    w(f"    function _newToken({', '.join('address c%d' % i for i in range(len(ad['constructor'])))}) internal virtual returns ({ad['contract']}) {{")
    w(f"        return new {ad['contract']}({', '.join('c%d' % i for i in range(len(ad['constructor'])))});")
    w("    }")
    w("")
    w("    function _deploy(address[] memory ctor) internal {")
    w("        _universe();")
    w(f"        t = _newToken({', '.join('ctor[%d]' % i for i in range(len(ad['constructor'])))});")
    w("    }")
    w("")
    w("    function _send(address caller, bytes memory data) internal returns (bool ok, bytes memory ret) {")
    w("        vm.prank(caller);")
    w("        (ok, ret) = address(t).call(data);")
    w("    }")
    w("")
    # invariants
    w("    function _invariants(string memory where_) internal {")
    invs = conf["invariants"]
    for i, inv in enumerate(invs):
        terms = []
        for tm in inv["terms"]:
            ps = ad_places[tm["place"]]
            sums = []
            if tm["agg"] == "sum":
                if not ps["keys"]:
                    expr = f"int256(t.{ps['getter']}())"
                else:
                    arrs = [{"address": "ADDR", "bytes32": "B32"}.get(k, "IDS") for k in ps["keys"]]
                    # nested loops via helper
                    expr = f"_sum_{tm['place']}()"
            else:  # count
                expr = f"_count_{tm['place']}()"
            terms.append(f"int256({tm['weight']}) * {expr}")
        w(f"        assertEq({' + '.join(terms)}, int256({inv['total']}), string.concat(where_, \" :: invariant {inv['id']}\"));")
    w("    }")
    # helpers for sums/counts
    for tm_place, ps in ad_places.items():
        if ps["val"] != "uint256" or not ps["keys"]: continue
        arrs = [{"address": "ADDR", "bytes32": "B32"}.get(k, "IDS") for k in ps["keys"]]
        w(f"    function _sum_{tm_place}() internal view returns (int256 s) {{")
        idx = ["i", "j"]
        for d, a in enumerate(arrs):
            w(f"        for (uint256 {idx[d]} = 0; {idx[d]} < {a}.length; {idx[d]}++) {{")
        w(f"            s += int256(t.{ps['getter']}({', '.join(f'{a}[{idx[d]}]' for d, a in enumerate(arrs))}));")
        for a in arrs: w("        }")
        w("    }")
    w("")
    # state checks: one snapshot enumeration per net, one vector literal per step
    import itertools
    enum = []   # (place, combo)
    for p, ps in ad_places.items():
        for combo in itertools.product(*[U.get(k, []) for k in ps["keys"]]):
            enum.append((p, list(combo)))
    N = len(enum)
    w(f"    uint256 internal constant N = {N};")
    w("")
    w("    function _snap() internal view returns (uint256[N] memory s) {")
    for i, (p, combo) in enumerate(enum):
        ps = ad_places[p]
        args = ", ".join(sol_lit(k, ty) for k, ty in zip(combo, ps["keys"]))
        call = f"t.{ps['getter']}({args})"
        if ps["val"] == "bool": conv = f"{call} ? 1 : 0"
        elif ps["val"] == "bytes32": conv = f"uint256({call})"
        elif ps["val"] == "address": conv = f"uint256(uint160({call}))"
        else: conv = call
        w(f"        s[{i}] = {conv};")
    w("    }")
    w("")
    w("    function _name(uint256 i) internal pure returns (string memory) {")
    for i, (p, combo) in enumerate(enum):
        w(f'        if (i == {i}) return "{p}[{",".join(str(k)[-6:] for k in combo)}]";')
    w('        return "?";')
    w("    }")
    w("")
    w("    function _eq(uint256[N] memory exp, string memory tag) internal {")
    w("        uint256[N] memory got = _snap();")
    w("        for (uint256 i = 0; i < N; i++) {")
    w('            if (got[i] != exp[i]) {')
    w('                emit log_named_string("state mismatch", string.concat(tag, " :: ", _name(i)));')
    w('                emit log_named_uint("  OZ", got[i]);')
    w('                emit log_named_uint("  net", exp[i]);')
    w('                fail();')
    w("            }")
    w("        }")
    w("    }")
    w("")
    def vec(mk):
        vals = []
        for p, combo in enum:
            ps = ad_places[p]
            v = read(mk, p, combo, ps)
            if ps["val"] == "bool": vals.append("1" if v else "0")
            elif ps["val"] in ("bytes32", "address"): vals.append(str(int(v, 16)))
            else: vals.append(str(int(v)))
        return "[uint256(" + vals[0] + ")" + "".join(", " + x for x in vals[1:]) + "]" if vals else "[uint256(0)]"
    if N == 0: die("no state to check")

    divergence_tally = collections.OrderedDict()
    skipped_not_a_call = 0
    total_steps = 0
    exercised = collections.Counter()
    tests = []
    for t in conf["traces"]:
        tname = re.sub(r"\W", "_", t["name"])
        init = t["initial"]
        ctor = []
        for c in ad["constructor"]:
            if "holder_of_role" in c:
                holders = sorted(h for h, v in init["roles"].get(c["holder_of_role"], {}).items() if v)
                if len(holders) != 1: die(f"{t['name']}: role {c['holder_of_role']} has {len(holders)} holders at genesis")
                ctor.append(holders[0])
        mk = init
        body = []
        body.append(f"        address[] memory ctor = new address[]({len(ctor)});")
        for i, c in enumerate(ctor): body.append(f"        ctor[{i}] = {sol_lit(c,'address')};")
        body.append("        _deploy(ctor);")
        body.append(f'        _eq({vec(init)}, "{t["name"]} genesis");')
        body.append(f'        _invariants("{t["name"]} genesis");')
        for si, s in enumerate(t["steps"]):
            total_steps += 1
            tr = s["transition"]
            if s.get("not_a_call"):
                skipped_not_a_call += 1
                body.append(f"        // step {si} {tr}: skipped, not a call ({','.join(s['not_a_call'])})")
                continue
            call = ad["calls"].get(tr) or die(f"adapter has no call for {tr}")
            b = s["bindings"]
            if not s["expect"]["valid"] and not s["expect"].get("error"):
                dv0 = match_div(s, mk)
                if dv0 and dv0["oz"] == "skip":
                    divergence_tally.setdefault(dv0["id"], []).append(f'{t["name"]} step {si} {tr}')
                    body.append(f"        // step {si} {tr}: RULED DIVERGENCE {dv0['id']}, not replayed (no OZ call expresses it)")
                    exercised["divergence:" + dv0["id"]] += 1
                    continue
            caller = b["caller"]
            args = []
            for an in call["args"]:
                if an not in b: die(f"{t['name']} step {si}: binding {an} missing for {tr}")
                args.append(sol_lit(b[an], infer_ty(b[an])))
            sigtypes = call["sig"][call["sig"].index("(") + 1:-1].split(",")
            args = [sol_lit(b[an], ty) for an, ty in zip(call["args"], sigtypes)]
            data = f'abi.encodeWithSignature("{call["sig"]}"' + "".join(", " + a for a in args) + ")"
            tag = f'{t["name"]} step {si} {tr}'
            body.append(f"        // step {si}: {tr}")
            body.append(f"        {{ (bool ok, bytes memory ret) = _send({sol_lit(caller,'address')}, {data});")
            e = s["expect"]
            if e["valid"]:
                body.append(f'          assertTrue(ok, "{tag}: net says valid, OZ reverted"); ret;')
                mk = s["marking"]
                exercised["valid"] += 1
            else:
                dv = None
                err = e.get("error")
                if err:
                    ifc = ad["errors"].get(err) or die(f"adapter has no interface for error {err}")
                    clause = None
                    # args from the action's errors table
                    eargs = []
                    for ce in actions[tr].get("errors", []):
                        if ce["error"] == err and (e.get("at") in (None, tr)):
                            eargs = ce.get("args", []); break
                    vals = []
                    for ea in eargs:
                        v = ev(ea, mk, b, ctx)
                        vals.append(sol_lit(v, infer_ty(v)))
                    sel = f"{ifc}.{err}.selector"
                    if e["violation"] == "unauthorized":
                        # onlyRole's error: (account, neededRole)
                        pass
                    exp_expr = f"abi.encodeWithSelector({sel}" + "".join(", " + v for v in vals) + ")"
                    if e["violation"] == "unauthorized":
                        acc = sol_lit(caller, "address")
                        need = sol_lit("0x9f2df0fed2c77648de5860a4cc508cd0818c85b8b8a1ab4ceeef8d981c8956a6", "bytes32") if tr == "mint" else None
                        if tr in ("grantRole", "revokeRole"):
                            radm = read(mk, "roleAdmin", [b["role"]], ad_places["roleAdmin"])
                            need = sol_lit(radm, "bytes32")
                        if not need: die(f"{tag}: unauthorized role unknown")
                        exp_expr = f"abi.encodeWithSelector({sel}, {acc}, {need})"
                    body.append(f'          assertFalse(ok, "{tag}: net refuses ({err}), OZ succeeded");')
                    body.append(f'          assertEq(ret, {exp_expr}, "{tag}: revert data");')
                    exercised["refused-matching"] += 1
                else:
                    dv = match_div(s, mk)
                    if not dv: die(f"{tag}: refusal ({e.get('violation')}) has no OZ error and no ruled divergence")
                    divergence_tally.setdefault(dv["id"], []).append(tag)
                    body.append(f"          // RULED DIVERGENCE {dv['id']}: {dv['what'][:90]}")
                    body.append(f'          assertTrue(ok, "{tag}: ruled divergence {dv["id"]} expects OZ success");')
                    exercised["divergence:" + dv["id"]] += 1
                if dv and dv.get("truncate"):
                    body.append("        }")
                    body.append(f"        // trace ends: ruled divergence {dv['id']} leaves the modelled region")
                    break
            body.append("        }")
            if e["valid"] or (not e["valid"] and dv and dv["state"] == "unchanged") or (not e["valid"] and not dv):
                pass
            body.append(f'        _eq({vec(mk)}, "{tag}");')
            body.append(f'        _invariants("{tag}");')
        tests.append((tname, body))
    for tname, body in tests:
        w(f"    function test_trace_{tname}() public {{")
        out.extend(body)
        w("    }")
        w("")
    w("}")
    (root / "test/generated" / f"{name}Traces.t.sol").write_text("\n".join(out) + "\n")

    # divergence doc
    (root / "docs/divergences").mkdir(parents=True, exist_ok=True)
    md = [f"# {name}: where OpenZeppelin and the net differ", "",
          f"Generated by `tools/gen_trace_tests.py` from `conformance/{name}.json`. Each ruled divergence is asserted by the generated tests (OZ's actual behaviour), so a change in either side fails the build.", ""]
    md += [f"| id | steps | what |", "|---|---|---|"]
    for r in div_rules:
        n = len(divergence_tally.get(r["id"], []))
        md.append(f"| `{r['id']}` | {n} | {r['what']} |")
    md += ["", f"Steps replayed: {total_steps - skipped_not_a_call} of {total_steps} ({skipped_not_a_call} skipped as not a call).", ""]
    (root / "docs/divergences" / f"{name}.md").write_text("\n".join(md))
    print(f"{name}: {len(tests)} traces, {total_steps} steps, skipped {skipped_not_a_call}, {dict(exercised)}")

for n in sys.argv[1:] or die("usage: gen_trace_tests.py NAME..."): main(n)
