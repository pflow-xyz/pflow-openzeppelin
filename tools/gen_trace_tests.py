#!/usr/bin/env python3
"""Conformance v6 traces -> Foundry tests that replay them on REAL OpenZeppelin.

    tools/gen_trace_tests.py ERC20 [ERC721 ...]

Inputs : nets/<N>.json, conformance/<N>.json, adapters/<N>.json
Output : test/generated/<N>Traces.t.sol, docs/divergences/<N>.md
Deterministic. The generator refuses (exit 1) a net verdict it cannot place: a
refusal without an OZ error and without a ruled divergence in the adapter is an
error, never a skipped step.

What each generated test does, per trace, on one deployment of the adapter
contract (OpenZeppelin's code, see src/):
  * deploy with the genesis marking's role holders / owner;
  * for each step send the transaction (vm.prank(caller)) with the step's
    bindings. A valid step must succeed and OZ's state, read through OZ's own
    getters, must equal the step's marking for every key the trace mentions. A
    refused step must revert with the exact revert data the net's error names
    (selector and arguments evaluated from the marking before the step), or be
    a ruled divergence in the adapter, which asserts OZ's actual behaviour;
  * after every step each P-invariant of the net is summed over those keys from
    OZ's own storage and must equal its genesis total.
Steps flagged not_a_call (a caller no key signs for) are skipped, as v6 says.

Adapter JSON (adapters/<N>.json):
  contract      Solidity adapter in src/ (OZ's code plus constructor / mint glue)
  constructor   [{holder_of_role: id} | {value_of_place: place}]  -> address args
  calls         transition -> {sig, args:[binding | {const, type}]}
  places        place -> {getter, keys:[type], val:type, perm?:[key index per
                getter arg]} ; the probe the net's place is read through
  errors        net error name -> Solidity type that declares it
  callbacks     binding -> {arg: call-arg name}  (receiver hook: the arg's
                address gets etched with an accepting / refusing receiver)
  divergences   ruled differences (see below)
Divergence: {id, when:{transition?, violation?, no_error?}, what, and one of
  oz:"success", state:"unchanged"|"changed", truncate?   OZ succeeds
  when.valid: true   the rule is about a step the net accepts (default: refusals)
  when.eq: [[expr, expr]]  both sides equal (e.g. ["shareOwner", "address(0)"])
  when.holds / when.not_holds: expressions (place[binding]..) that must be truthy / falsy
  oz:"skip"                                              net refusal has no OZ call
  oz:{"revert":"ErrName"}                                OZ reverts with another error
  oz:{"revert_any":["A","B"]}                            OZ reverts with one of these (an order-of-checks difference)
}
"""
import json, re, sys, pathlib, collections, itertools

root = pathlib.Path(__file__).resolve().parent.parent
ZERO20 = "0x" + "00" * 20
HEX40 = re.compile(r"^0x[0-9a-fA-F]{40}$")
HEX64 = re.compile(r"^0x[0-9a-fA-F]{64}$")
KEYARR = {"address": "ADDR", "bytes32": "B32"}
REMAP = False   # adapters with remap_addresses: trace address N is vm.addr(N), so a step can be signed

def die(m): print("gen_trace_tests: " + m, file=sys.stderr); sys.exit(1)
def karr(ty): return KEYARR.get(ty, "IDS")

def sol_lit(v, ty):
    if ty == "address":
        if not (isinstance(v, str) and HEX40.match(v)): die(f"bad address {v!r}")
        if REMAP: return "address(0)" if int(v, 16) == 0 else "_a(%d)" % int(v, 16)
        return "address(uint160(%d))" % int(v, 16)
    if ty == "bytes32": return "bytes32(uint256(%d))" % int(v, 16)
    if ty == "bool": return "true" if v else "false"
    if ty.startswith("uint"): return str(int(v))
    if ty == "bytes": return 'hex"' + ((v or "")[2:] if isinstance(v, str) else "") + '"'
    die(f"literal of type {ty}")

def infer_ty(v):
    if isinstance(v, bool): return "bool"
    if isinstance(v, int): return "uint256"
    if isinstance(v, str) and HEX40.match(v): return "address"
    if isinstance(v, str) and HEX64.match(v): return "bytes32"
    die(f"cannot type {v!r}")

def zero(ty): return {"bool": False, "address": ZERO20, "bytes32": "0x" + "00" * 32}.get(ty, 0)

def lookup(m, keys):
    for k in keys:
        if not isinstance(m, dict): return None
        low = {str(kk).lower(): vv for kk, vv in m.items()}
        if str(k).lower() not in low: return None
        m = low[str(k).lower()]
    return m

def read(marking, place, keys, spec):
    v = lookup(marking.get(place, {}), keys) if spec["keys"] else marking.get(place, 0)
    return zero(spec["val"]) if v is None else v

def ev(expr, marking, b, places):
    """error-arg expressions: literal | binding | place[k]..[k] | binding[...]"""
    expr = expr.strip()
    if re.fullmatch(r"-?\d+", expr): return int(expr)
    if expr == "address(0)": return ZERO20
    m = re.fullmatch(r"(\w+)((\[[^\]]+\])*)", expr)
    if not m: die(f"error arg expression {expr!r}")
    name, idx = m.group(1), re.findall(r"\[([^\]]+)\]", m.group(2))
    if not idx:
        if name in b: return b[name]
        if name in places and not places[name]["keys"]: return marking.get(name, 0)
        die(f"unbound {name} in {expr!r}")
    keys = [ev(i, marking, b, places) for i in idx]
    if name in b and isinstance(b[name], list): return b[name][keys[0]]
    return read(marking, name, keys, places[name])

def access_error(net, action, b, mk, places, ad):
    """(error name, [(value, type)]) for a failed access modifier."""
    acc = action.get("access") or die(f"{action['id']}: unauthorized without access")
    caller = b["caller"]
    if acc == "onlyOwner": return "OwnableUnauthorizedAccount", [(caller, "address")]
    m = re.fullmatch(r"onlyRole\((.+)\)", acc) or die(f"access {acc}")
    r = m.group(1).strip()
    roles = {x["name"]: x["id"] for x in net["schema"].get("roles", [])}
    if r in roles: rid = roles[r]
    elif r == "getRoleAdmin(role)": rid = read(mk, "roleAdmin", [b["role"]], places["roleAdmin"])
    else: die(f"role expression {r}")
    return "AccessControlUnauthorizedAccount", [(caller, "address"), (rid, "bytes32")]

def main(name):
    net = json.loads((root / "nets" / f"{name}.json").read_text())
    conf = json.loads((root / "conformance" / f"{name}.json").read_text())
    ad = json.loads((root / "adapters" / f"{name}.json").read_text())
    schema = net["schema"]
    actions = {a["id"]: a for a in schema["actions"]}
    global REMAP
    REMAP = bool(ad.get("remap_addresses"))
    P = ad["places"]
    dut = ad["contract"]

    # ---- key universes per type
    uni = collections.defaultdict(set)
    def scan_marking(mk):
        for p, spec in P.items():
            def walk(v, d):
                if d == len(spec["keys"]): return
                for k, vv in (v or {}).items():
                    uni[spec["keys"][d]].add(int(k) if spec["keys"][d].startswith("uint") else k.lower())
                    walk(vv, d + 1)
            walk(mk.get(p), 0)
    uint_names = set()
    for arc in schema["arcs"]:
        pl = arc["source"] if arc["source"] in P else arc["target"]
        if pl in P:
            for i, k in enumerate(arc.get("keys", [])):
                if i < len(P[pl]["keys"]) and P[pl]["keys"][i].startswith("uint"): uint_names.add(k)
    for t in conf["traces"]:
        scan_marking(t["initial"])
        for s in t["steps"]:
            if "marking" in s: scan_marking(s["marking"])
            for k, v in s["bindings"].items():
                if isinstance(v, str) and HEX40.match(v): uni["address"].add(v.lower())
                elif isinstance(v, str) and HEX64.match(v): uni["bytes32"].add(v.lower())
                elif k in uint_names and isinstance(v, int): uni["uint256"].add(v)
                elif k in uint_names and isinstance(v, list): uni["uint256"].update(v)
    uni["address"].add(ZERO20)
    U = {ty: sorted(vs) for ty, vs in uni.items()}
    for p, spec in P.items():
        for ty in spec["keys"]: U.setdefault(ty, [])

    rules = ad.get("divergences", [])
    def match_div(step, mk):
        e = step["expect"]
        for r in rules:
            w = r["when"]
            if e["valid"] != bool(w.get("valid", False)): continue
            if "transition" in w and w["transition"] != step["transition"]: continue
            if "violation" in w and w["violation"] != e.get("violation"): continue
            if w.get("no_error") and e.get("error"): continue
            if "error" in w and w["error"] != e.get("error"): continue
            if any(str(ev(x, mk, step["bindings"], P)).lower() != str(ev(y, mk, step["bindings"], P)).lower() for x, y in w.get("eq", [])): continue
            if any(not ev(x, mk, step["bindings"], P) for x in w.get("holds", [])): continue
            if any(ev(x, mk, step["bindings"], P) for x in w.get("not_holds", [])): continue
            return r
        return None

    out = []; w = out.append
    w("// SPDX-License-Identifier: MIT")
    w(f"// Code generated by tools/gen_trace_tests.py from conformance/{name}.json (conformance v6,")
    w(f"// pflow-rs.lock) and adapters/{name}.json; DO NOT EDIT.")
    w("pragma solidity ^0.8.20;")
    w("")
    w('import {Test} from "forge-std/Test.sol";')
    for imp in ad.get("imports", []): w(f'import "{imp}";')
    w(f'import {{{dut}}} from "../../src/{dut}.sol";')
    for extra in ad.get("src_imports", []): w(f'import {{{extra}}} from "../../src/{extra}.sol";')
    w("")
    nctor = len(ad["constructor"])
    w(f"contract {name}TracesTest is Test {{")
    w(f"    {dut} internal t;")
    for ty in ("address", "bytes32", "uint256"):
        if ty in U: w(f"    {'address' if ty=='address' else ty}[] internal {karr(ty)};")
    w("")
    w("    function _universe() internal {")
    for ty, vs in sorted(U.items()):
        for v in vs: w(f"        {karr(ty)}.push({sol_lit(v, ty)});")
    w("    }")
    w("")
    w("    /// The device under test. Mutation tests override this with a deliberately broken copy.")
    w(f"    function _newDut({', '.join('address c%d' % i for i in range(nctor))}) internal virtual returns ({dut}) {{")
    w(f"        return new {dut}({', '.join('c%d' % i for i in range(nctor))});")
    w("    }")
    w("")
    w("    function _deploy(address[] memory ctor) internal {")
    w("        _universe();")
    w(f"        t = _newDut({', '.join('ctor[%d]' % i for i in range(nctor))});")
    w("    }")
    w("")
    if REMAP:
        w("    /// trace address N is the account of private key N (zero stays zero): steps can be signed")
        w("    function _a(uint256 n) internal pure returns (address) {")
        w("        return vm.addr(n);")
        w("    }")
        w("")
    if any(c.get("kind") == "permit" for c in ad["calls"].values()):
        w("    bytes32 internal constant PERMIT_TYPEHASH = keccak256(\"Permit(address owner,address spender,uint256 value,uint256 nonce,uint256 deadline)\");")
        w("")
        w("    /// permit calldata signed by key `signerKey` over the token's own EIP-712 domain and the owner's current")
        w("    /// nonce; signerKey 0 is the net's malformed signature (v = r = s = 0, which recovers address(0)).")
        w("    function _permitData(address owner, address spender, uint256 value, uint256 deadline, uint256 signerKey) internal returns (bytes memory) {")
        w("        uint8 v; bytes32 r; bytes32 s;")
        w("        if (signerKey != 0) {")
        w("            bytes32 structHash = keccak256(abi.encode(PERMIT_TYPEHASH, owner, spender, value, t.nonces(owner), deadline));")
        w("            bytes32 digest = keccak256(abi.encodePacked(\"\\x19\\x01\", t.DOMAIN_SEPARATOR(), structHash));")
        w("            (v, r, s) = vm.sign(signerKey, digest);")
        w("        }")
        w("        return abi.encodeWithSignature(\"permit(address,address,uint256,uint256,uint8,bytes32,bytes32)\", owner, spender, value, deadline, v, r, s);")
        w("    }")
        w("")
    w("    function _send(address caller, bytes memory data) internal returns (bool ok, bytes memory ret) {")
    w("        vm.prank(caller);")
    w("        (ok, ret) = address(t).call(data);")
    w("    }")
    w("")
    if ad.get("callbacks"):
        w("    function _etchReceiver(address who, bool accept) internal {")
        w(f"        vm.etch(who, address(new {ad['receiver_stub']}(accept)).code);")
        w("        // the stub reads its mode from storage slot 0: set it on the etched account")
        w("        vm.store(who, bytes32(uint256(0)), bytes32(uint256(accept ? 1 : 0)));")
        w("    }")
        w("")

    def getter_call(p, combo):
        ps = P[p]
        order = ps.get("perm") or list(range(len(combo)))
        args = ", ".join(sol_lit(combo[i], ps["keys"][i]) for i in order)
        return f"t.{ps['getter']}({args})"

    # ---- invariants
    w("    function _invariants(string memory where_) internal {")
    for inv in conf["invariants"]:
        terms = []
        for tm in inv["terms"]:
            ps = P[tm["place"]]
            if tm["agg"] == "sum":
                expr = f"int256(t.{ps['getter']}())" if not ps["keys"] else f"_sum_{tm['place']}()"
            else: expr = f"_count_{tm['place']}()"
            terms.append(f"int256({tm['weight']}) * {expr}")
        w(f"        assertEq({' + '.join(terms)}, int256({inv['total']}), string.concat(where_, \" :: invariant {inv['id']}\"));")
    if not conf["invariants"]: w("        where_;")
    w("    }")
    need_sum = {tm["place"] for inv in conf["invariants"] for tm in inv["terms"] if tm["agg"] == "sum" and P[tm["place"]]["keys"]}
    need_cnt = {tm["place"] for inv in conf["invariants"] for tm in inv["terms"] if tm["agg"] == "count"}
    for p in sorted(need_sum):
        ps = P[p]; idx = "ijk"
        w(f"    function _sum_{p}() internal view returns (int256 s) {{")
        for d, ty in enumerate(ps["keys"]): w(f"        for (uint256 {idx[d]} = 0; {idx[d]} < {karr(ty)}.length; {idx[d]}++) {{")
        order = ps.get("perm") or list(range(len(ps["keys"])))
        w(f"            s += int256(t.{ps['getter']}({', '.join(f'{karr(ps['keys'][d])}[{idx[d]}]' for d in order)}));")
        for _ in ps["keys"]: w("        }")
        w("    }")
    for p in sorted(need_cnt):
        ps = P[p]
        if len(ps["keys"]) != 1: die("count() over a one-key place only")
        w(f"    function _count_{p}() internal view returns (int256 c) {{")
        w(f"        for (uint256 i = 0; i < {karr(ps['keys'][0])}.length; i++) {{")
        zero_expr = {"address": "address(0)", "bytes32": "bytes32(0)", "bool": "false"}.get(ps["val"], "0")
        w(f"            if (t.{ps['getter']}({karr(ps['keys'][0])}[i]) != {zero_expr}) c++;")
        w("        }")
        w("    }")
    w("")

    # ---- snapshot of the whole state
    enum = []
    for p, ps in P.items():
        for combo in itertools.product(*[U.get(k, []) for k in ps["keys"]]):
            enum.append((p, list(combo)))
    N = len(enum)
    if N == 0: die("no state to check")
    w(f"    uint256 internal constant N = {N};")
    w("")
    w("    function _snap() internal view returns (uint256[N] memory s) {")
    for i, (p, combo) in enumerate(enum):
        call = getter_call(p, combo); val = P[p]["val"]
        conv = {"bool": f"{call} ? 1 : 0", "bytes32": f"uint256({call})", "address": f"uint256(uint160({call}))"}.get(val, call)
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
    w("            if (got[i] != exp[i]) {")
    w('                emit log_named_string("state mismatch", string.concat(tag, " :: ", _name(i)));')
    w('                emit log_named_uint("  OZ", got[i]);')
    w('                emit log_named_uint("  net", exp[i]);')
    w("                fail();")
    w("            }")
    w("        }")
    w("    }")
    w("")
    def vec(mk):
        vals = []
        for p, combo in enum:
            ps = P[p]; v = read(mk, p, combo, ps)
            if ps["val"] == "address" and REMAP: vals.append(f"uint256(uint160({sol_lit(v, 'address')}))")
            else: vals.append(("1" if v else "0") if ps["val"] == "bool" else str(int(v, 16)) if ps["val"] in ("bytes32", "address") else str(int(v)))
        return "[uint256(" + vals[0] + ")" + "".join(", " + x for x in vals[1:]) + "]"

    tally = collections.OrderedDict(); skipped = 0; total = 0; exercised = collections.Counter(); tests = []
    for t in conf["traces"]:
        tname = re.sub(r"\W", "_", t["name"]); init = t["initial"]; mk = init
        ctor = []
        for c in ad["constructor"]:
            if "holder_of_role" in c:
                hs = sorted(h for h, v in init["roles"].get(c["holder_of_role"], {}).items() if v)
                if len(hs) != 1: die(f"{t['name']}: role {c['holder_of_role']} has {len(hs)} holders at genesis")
                ctor.append(hs[0])
            elif "value_of_place" in c: ctor.append(init[c["value_of_place"]])
            else: die("constructor spec")
        body = [f"        address[] memory ctor = new address[]({len(ctor)});"]
        body += [f"        ctor[{i}] = {sol_lit(c,'address')};" for i, c in enumerate(ctor)]
        body += ["        _deploy(ctor);", f'        _eq({vec(init)}, "{t["name"]} genesis");', f'        _invariants("{t["name"]} genesis");']
        for si, s in enumerate(t["steps"]):
            total += 1; tr = s["transition"]; b = s["bindings"]; e = s["expect"]
            tag = f'{t["name"]} step {si} {tr}'
            if s.get("not_a_call"):
                skipped += 1; body.append(f"        // step {si} {tr}: skipped, not a call ({','.join(s['not_a_call'])})"); continue
            call = ad["calls"].get(tr) or die(f"adapter has no call for {tr}")
            dv = None
            if not e["valid"] and not e.get("error"):
                dv = match_div(s, mk)
                if not dv: die(f"{tag}: refusal ({e.get('violation')}) has no OZ error and no ruled divergence")
            else:
                dv = match_div(s, mk)   # a rule may also claim a step the net answers
            if dv and dv["oz"] == "skip":
                tally.setdefault(dv["id"], []).append(tag)
                body.append(f"        // step {si} {tr}: RULED DIVERGENCE {dv['id']}, not replayed (no OZ call expresses it)")
                exercised["divergence:" + dv["id"]] += 1; continue
            sigtypes = [x for x in call["sig"][call["sig"].index("(") + 1:-1].split(",") if x]
            body.append(f"        // step {si}: {tr}")
            body.append("        {")
            args = []
            for an, ty in zip(call["args"], sigtypes):
                if isinstance(an, dict): args.append(sol_lit(an["const"], an["type"])); continue
                if an not in b: die(f"{tag}: binding {an} missing")
                if ty.endswith("[]"):
                    var = f"{an}_{si}"
                    body.append(f"          uint256[] memory {var} = new uint256[]({len(b[an])});")
                    body += [f"          {var}[{i}] = {x};" for i, x in enumerate(b[an])]
                    args.append(var)
                else: args.append(sol_lit(b[an], ty))
            for bname, cb in ad.get("callbacks", {}).items():
                if bname in b:
                    recv = b[cb["arg"]]
                    body.append(f"          _etchReceiver({sol_lit(recv,'address')}, {'true' if b[bname] else 'false'});")
            data = f'abi.encodeWithSignature("{call["sig"]}"' + "".join(", " + a for a in args) + ")"
            if call.get("kind") == "permit":
                body.append(f"          vm.warp({int(b['now'])});")
                data = f"_permitData({sol_lit(b['owner'],'address')}, {sol_lit(b['spender'],'address')}, {int(b['value'])}, {int(b['deadline'])}, {int(b['signer'], 16)})"
            body.append(f"          (bool ok, bytes memory ret) = _send({sol_lit(b['caller'],'address')}, {data});")
            if e["valid"] and dv and isinstance(dv["oz"], dict):
                tally.setdefault(dv["id"], []).append(tag)
                if s["marking"] != mk and not dv.get("truncate"): die(f"{tag}: net changes state but OZ reverts; the rule needs truncate")
                body.append(f"          // RULED DIVERGENCE {dv['id']}: {dv['what'][:100]}")
                body.append(f'          assertFalse(ok, "{tag}: ruled divergence {dv["id"]} expects an OZ revert");')
                if "revert" in dv["oz"]:
                    ifc = ad["errors"][dv["oz"]["revert"]]
                    body.append(f'          assertEq(bytes4(ret), {ifc}.{dv["oz"]["revert"]}.selector, "{tag}: OZ error");')
                exercised["divergence:" + dv["id"]] += 1
            elif e["valid"]:
                body.append(f'          assertTrue(ok, "{tag}: net says valid, OZ reverted"); ret;')
                mk = s["marking"]; exercised["valid"] += 1
            elif dv and dv["oz"] == "success":
                tally.setdefault(dv["id"], []).append(tag)
                body.append(f"          // RULED DIVERGENCE {dv['id']}: {dv['what'][:100]}")
                body.append(f'          assertTrue(ok, "{tag}: ruled divergence {dv["id"]} expects OZ success"); ret;')
                exercised["divergence:" + dv["id"]] += 1
            elif dv and isinstance(dv["oz"], dict) and "revert_any" in dv["oz"]:
                tally.setdefault(dv["id"], []).append(tag)
                body.append(f"          // RULED DIVERGENCE {dv['id']}: {dv['what'][:100]}")
                body.append(f'          assertFalse(ok, "{tag}: ruled divergence {dv["id"]} expects an OZ revert");')
                conds = " || ".join(f'bytes4(ret) == {ad["errors"][n]}.{n}.selector' for n in dv["oz"]["revert_any"])
                body.append(f'          assertTrue({conds}, "{tag}: OZ error not in the ruled set");')
                exercised["divergence:" + dv["id"]] += 1
            elif dv and isinstance(dv["oz"], dict):
                tally.setdefault(dv["id"], []).append(tag)
                ifc = ad["errors"].get(dv["oz"]["revert"]) or die(f"no interface for {dv['oz']['revert']}")
                body.append(f"          // RULED DIVERGENCE {dv['id']}: {dv['what'][:100]}")
                body.append(f'          assertFalse(ok, "{tag}: ruled divergence {dv["id"]} expects an OZ revert");')
                body.append(f'          assertEq(bytes4(ret), {ifc}.{dv["oz"]["revert"]}.selector, "{tag}: OZ error");')
                exercised["divergence:" + dv["id"]] += 1
            else:
                err = e["error"]
                if e["violation"] == "unauthorized":
                    en, vals = access_error(net, actions[tr], b, mk, P, ad)
                    if en != err: die(f"{tag}: access error {en} != net's {err}")
                    lit = [sol_lit(v, ty) for v, ty in vals]
                else:
                    eargs = next((ce.get("args", []) for ce in actions[tr].get("errors", []) if ce["error"] == err and ce["clause"] == e.get("clause", ce["clause"])), None)
                    if eargs is None: die(f"{tag}: no error table entry for {err}")
                    lit = []
                    for ea in eargs:
                        v = ev(ea, mk, b, P); lit.append(sol_lit(v, infer_ty(v)))
                ifc = ad["errors"].get(err) or die(f"adapter has no interface for error {err}")
                body.append(f'          assertFalse(ok, "{tag}: net refuses ({err}), OZ succeeded");')
                body.append(f'          assertEq(ret, abi.encodeWithSelector({ifc}.{err}.selector{"".join(", " + x for x in lit)}), "{tag}: revert data");')
                exercised["refused-matching"] += 1
            body.append("        }")
            if dv and dv.get("truncate"):
                body.append(f"        // trace ends: ruled divergence {dv['id']} leaves the modelled region"); break
            if dv and dv.get("state") == "changed": die(f"{tag}: a state-changing divergence must truncate")
            body += [f'        _eq({vec(mk)}, "{tag}");', f'        _invariants("{tag}");']
        tests.append((tname, body))
    for tname, body in tests:
        w(f"    function test_trace_{tname}() public {{"); out.extend(body); w("    }"); w("")
    w("}")
    if ad.get("receiver_stub") and ad.get("callbacks"): pass
    (root / "test/generated" / f"{name}Traces.t.sol").write_text("\n".join(out) + "\n")

    (root / "docs/divergences").mkdir(parents=True, exist_ok=True)
    md = [f"# {name}: where OpenZeppelin and the net differ", "",
          f"Generated by `tools/gen_trace_tests.py` from `conformance/{name}.json`. Each ruled divergence is asserted by the generated tests (OZ's actual behaviour), so a change on either side fails the build.", "",
          "| id | steps | what |", "|---|---|---|"]
    for r in rules: md.append(f"| `{r['id']}` | {len(tally.get(r['id'], []))} | {r['what']} |")
    md += ["", f"Steps replayed: {total - skipped} of {total} ({skipped} skipped as not a call). Net verdicts: {dict(exercised)}.", ""]
    (root / "docs/divergences" / f"{name}.md").write_text("\n".join(md))
    print(f"{name}: {len(tests)} traces, {total} steps, skipped {skipped}, {dict(exercised)}")

for n in sys.argv[1:] or die("usage: gen_trace_tests.py NAME..."): main(n)
