#!/usr/bin/env python3
"""Export what this repo knows as one JSON-LD graph: graph/openzeppelin.jsonld.

Deterministic; no network. The pflow ontology (ontology.pflow.xyz) reads this file
(its `openzeppelin` module) to make each formalized contract a traversable node:

  Formalization --models--> Net --hasPlace/hasTransition--> Place/Transition
  Formalization --implementedBy--> UpstreamContract (repo, tag, commit, path)
  Net --hasInvariant--> Invariant (text, total, status: checked|proved, evidence)
  Formalization --hasDivergence--> Divergence (id, what, steps exercised)
  Formalization --hasConformance--> Result (traces, steps replayed, mutants)

Evidence is read from the files that produce it, never typed here:
  nets/, conformance/, adapters/, docs/divergences/*.md (counts), mutants/*.t.sol
  (contract Mutant* count), proofs/status.json (+ lean/ theorem lookup).
"""
import json, re, sys, pathlib

root = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://github.com/pflow-xyz/pflow-openzeppelin"
IRI = "https://ontology.pflow.xyz/oz/"
ctx = {
    "oz": IRI, "schema": "https://schema.org/", "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "ns": "https://ontology.pflow.xyz/ns#",
    "label": "rdfs:label", "url": {"@id": "schema:url", "@type": "@id"},
    "models": {"@id": "oz:models", "@type": "@id"}, "implementedBy": {"@id": "oz:implementedBy", "@type": "@id"},
    "hasPlace": {"@id": "oz:hasPlace", "@type": "@id"}, "hasTransition": {"@id": "oz:hasTransition", "@type": "@id"},
    "hasInvariant": {"@id": "oz:hasInvariant", "@type": "@id"}, "hasDivergence": {"@id": "oz:hasDivergence", "@type": "@id"},
    "composes": {"@id": "oz:composes", "@type": "@id"}, "readsPlace": {"@id": "oz:readsPlace", "@type": "@id"},
    "writesPlace": {"@id": "oz:writesPlace", "@type": "@id"}, "mirrors": {"@id": "oz:mirrors", "@type": "@id"},
}

def lean_has(theorem):
    d = root / "lean"
    if not d.exists(): return False
    pat = re.compile(r"\b(theorem|lemma)\s+" + re.escape(theorem.split(".")[-1]) + r"\b")   # declared inside `namespace`
    return any(pat.search(p.read_text()) for p in d.rglob("*.lean") if ".lake" not in p.parts)

def main():
    names = [l.strip() for l in (root / "contracts.txt").read_text().split() if l.strip()]
    status = json.loads((root / "proofs/status.json").read_text())["invariants"]
    g = []
    for name in names:
        netf, conff, adf = (root / d / f"{name}.json" for d in ("nets", "conformance", "adapters"))
        if not (netf.exists() and conff.exists() and adf.exists()): continue
        net, conf, ad = json.loads(netf.read_text()), json.loads(conff.read_text()), json.loads(adf.read_text())
        sch = net["schema"]; nid = f"{IRI}net/{name}"; fid = f"{IRI}formalization/{name}"
        # divergence counts, read back from the generated doc
        doc = (root / "docs/divergences" / f"{name}.md").read_text()
        counts = {m.group(1): int(m.group(2)) for m in re.finditer(r"^\| `([^`]+)` \| (\d+) \|", doc, re.M)}
        replayed = re.search(r"Steps replayed: (\d+) of (\d+)", doc)
        mut = root / "mutants" / f"{name}Mutants.t.sol"
        nmut = len(re.findall(r"^contract Mutant", mut.read_text(), re.M)) if mut.exists() else 0
        g.append({"@id": nid, "@type": "oz:Net", "label": f"pflow/{name}", "schema:name": net["id"],
                  "composes": [f"{IRI}net/{i['standard'].split('/')[-1]}" for i in net.get("includes", [])],
                  "hasPlace": [f"{nid}#place:{s['id']}" for s in sch["states"]],
                  "hasTransition": [f"{nid}#transition:{a['id']}" for a in sch["actions"]],
                  "oz:provenance": net.get("provenance", [])})
        for s in sch["states"]:
            g.append({"@id": f"{nid}#place:{s['id']}", "@type": "oz:Place", "label": s["id"], "oz:type": s["type"]})
        for a in sch["actions"]:
            t = {"@id": f"{nid}#transition:{a['id']}", "@type": "oz:Transition", "label": a["id"]}
            if a.get("guard"): t["oz:guard"] = a["guard"]
            if a.get("access"): t["oz:access"] = a["access"]
            t["readsPlace"] = sorted({f"{nid}#place:{x['source']}" for x in sch["arcs"] if x["target"] == a["id"] and x["source"] in {q['id'] for q in sch['states']}})
            t["writesPlace"] = sorted({f"{nid}#place:{x['target']}" for x in sch["arcs"] if x["source"] == a["id"] and x["target"] in {q['id'] for q in sch['states']}})
            t["oz:solidity"] = ad["calls"].get(a["id"], {}).get("sig")
            t["oz:ozError"] = sorted({e["error"] for e in a.get("errors", [])})
            g.append(t)
        inv_ids = []
        for inv in conf["invariants"]:
            iid = f"{nid}#invariant:{inv['id']}"; inv_ids.append(iid)
            st = status.get(f"{name}/{inv['id']}", {"status": "checked"})
            if st["status"] == "proved" and not lean_has(st.get("lean", "")): sys.exit(f"{iid}: marked proved but theorem {st.get('lean')!r} not found in lean/")
            g.append({"@id": iid, "@type": "oz:Invariant", "label": inv["text"], "oz:total": inv["total"], "oz:basis": inv["basis"],
                      "oz:status": st["status"], "oz:evidence": st.get("lean") or f"{len(conf['traces'])} conformance traces on real OpenZeppelin, every step"})
        net_node = next(x for x in g if x["@id"] == nid); net_node["hasInvariant"] = inv_ids
        div_ids = []
        for dv in ad.get("divergences", []):
            did = f"{fid}#divergence:{dv['id']}"; div_ids.append(did)
            g.append({"@id": did, "@type": "oz:Divergence", "label": dv["id"], "oz:what": dv["what"], "oz:stepsExercised": counts.get(dv["id"], 0),
                      "oz:ozBehaviour": dv["oz"] if isinstance(dv["oz"], str) else json.dumps(dv["oz"], sort_keys=True)})
        up_ids = []
        for u in ad.get("upstream", []):
            uid = f"{u['repo']}/blob/{u['tag']}/{u['path']}"; up_ids.append(uid)
            g.append({"@id": uid, "@type": "oz:UpstreamContract", "label": u["path"].split("/")[-1], "oz:tag": u["tag"], "oz:commit": u["commit"], "url": uid})
        g.append({"@id": fid, "@type": "oz:Formalization", "label": f"{name}: pflow net as the spec for OpenZeppelin {name}",
                  "models": nid, "implementedBy": up_ids, "hasDivergence": div_ids, "oz:adapter": f"{BASE}/blob/main/src/{ad['contract']}.sol",
                  "url": f"{BASE}/blob/main/docs/divergences/{name}.md",
                  "oz:conformanceTraces": len(conf["traces"]), "oz:stepsReplayed": int(replayed.group(1)) if replayed else 0,
                  "oz:stepsInTraces": int(replayed.group(2)) if replayed else 0, "oz:mutants": nmut})
    out = {"@context": ctx, "@graph": g}
    p = root / "graph" / "openzeppelin.jsonld"
    p.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(f"{p.relative_to(root)}: {len(g)} nodes")

main()
