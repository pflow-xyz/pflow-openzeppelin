#!/usr/bin/env python3
"""Slice pflow-rs's canonical nets and conformance v6 file into per-contract JSON.

    tools/import_pflow.py [PFLOW_RS_CHECKOUT]    (default ../pflow-rs)

Writes nets/<Name>.json, conformance/<Name>.json and pflow-rs.lock. Deterministic:
same inputs, same bytes. Nothing here is edited by hand; fix model bugs in
pflow-rs and re-import (see README, "Fixing the model").
"""
import hashlib, json, subprocess, sys, pathlib

root = pathlib.Path(__file__).resolve().parent.parent
src = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else root.parent / "pflow-rs").resolve()
std_p = src / "crates/pflow-tokenmodel/testdata/standards.json"
conf_p = src / "crates/pflow-cel/testdata/conformance.json"

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p, o): p.write_text(json.dumps(o, indent=1, sort_keys=True) + "\n")

std = json.loads(std_p.read_text())
conf = json.loads(conf_p.read_text())
want = [l.strip() for l in (root / "contracts.txt").read_text().split() if l.strip()]
commit = subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

for name in want:
    nid = f"pflow/{name}"
    s = [x for x in std["standards"] if x["id"] == nid]
    if not s:
        print(f"skip {nid}: not a canonical standard"); continue
    dump(root / "nets" / f"{name}.json", s[0])
    dump(root / "conformance" / f"{name}.json", {
        "net": nid,
        "conformance_version": conf["version"],
        "traces": [t for t in conf["traces"] if t["net"] == nid],
        "invariants": [i for i in conf["invariants"] if i["net"] == nid],
        "trace_bounds": [g for g in conf["trace_bounds"]["graphs"] if g["net"] == nid],
        "invariants_refuted": [i for i in conf["trace_bounds"]["invariants_refuted"] if i["net"] == nid],
        "initial_markings": [m for m in conf["initial_markings"] if m.get("net") == nid],
    })
    print("imported", nid)

dump(root / "pflow-rs.lock", {
    "pflow_rs_commit": commit,
    "standards_json_sha256": sha(std_p),
    "conformance_json_sha256": sha(conf_p),
    "conformance_version": conf["version"],
})
