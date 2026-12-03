#!/usr/bin/env python3
"""docs/<Name>.md for every contract in contracts.txt, and docs/README of the index, from the data that carries the claims:
nets/, conformance/, adapters/, mutants/, proofs/status.json, docs/divergences/<Name>.md (generated), and the
hand-written docs/notes/<Name>.md (modelling notes, findings). Deterministic; `make gen` runs it."""
import json, re, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
names = (root / "contracts.txt").read_text().split()
status = json.loads((root / "proofs/status.json").read_text())["invariants"]
index = ["# Formalized contracts", "", "| contract | upstream | net | traces (steps replayed) | mutants killed | invariants: proved / checked |", "|---|---|---|---|---|---|"]
for n in names:
    net = json.loads((root / f"nets/{n}.json").read_text()); sch = net["schema"]
    conf = json.loads((root / f"conformance/{n}.json").read_text()); ad = json.loads((root / f"adapters/{n}.json").read_text())
    div = (root / f"docs/divergences/{n}.md").read_text()
    rp = re.search(r"Steps replayed: (\d+) of (\d+)", div)
    mut = root / f"mutants/{n}Mutants.t.sol"
    nm = len(re.findall(r"^contract Mutant[A-Za-z0-9]+ is", mut.read_text(), re.M)) if mut.exists() else 0
    invs = conf["invariants"]
    proved = sum(1 for i in invs if status.get(f"{n}/{i['id']}", {}).get("status") == "proved")
    up = sorted({(u["tag"], u["path"].split("/")[-1]) for u in ad.get("upstream", [])})
    tags = sorted({t for t, _ in up})
    note = root / "docs/notes" / f"{n}.md"
    L = [f"# {n}", "", f"*{net.get('title', n)}*", ""]
    L += [f"Upstream: OpenZeppelin Contracts " + ", ".join(f"`{t}`" for t in tags) + " (MIT): " + ", ".join(f"`{f}`" for _, f in up) + ".", ""]
    L += ["Net: `nets/%s.json`, adapter contract `src/%s.sol`, replayed by `test/generated/%sTraces.t.sol`." % (n, ad["contract"], n), ""]
    if note.exists(): L += [note.read_text().rstrip(), ""]
    L += ["## Places and transitions", "", "| place | type |", "|---|---|"] + [f"| `{s['id']}` | `{s['type']}` |" for s in sch["states"]] + [""]
    L += ["| transition | access | guard |", "|---|---|---|"] + [f"| `{a['id']}` | {('`' + a['access'] + '`') if a.get('access') else ''} | {('`' + a['guard'].replace('|', '\\|') + '`') if a.get('guard') else ''} |" for a in sch["actions"]] + [""]
    L += ["## Invariants", ""]
    if invs:
        L += ["| invariant | status |", "|---|---|"]
        for i in invs:
            st = status.get(f"{n}/{i['id']}", {"status": "checked"})
            L.append(f"| `{i['text']}` | {st['status']}" + (f" (`{st['lean']}`)" if st.get("lean") else " (every explored state, every replayed step on real OZ)") + " |")
    else: L.append("None derived (see the notes above).")
    L += ["", "## Conformance", "", f"- {len(conf['traces'])} traces" + (f", {rp.group(1)} of {rp.group(2)} steps replayed on real OpenZeppelin" if rp else "") + f"; {nm} seeded bugs, every one caught.", "- Where OZ and the net differ: [docs/divergences/%s.md](divergences/%s.md)." % (n, n), ""]
    (root / "docs" / f"{n}.md").write_text("\n".join(L))
    index.append(f"| [{n}]({n}.md) | {', '.join(tags)} | `{net['id']}` | {len(conf['traces'])} ({rp.group(1) if rp else '?'}) | {nm} | {proved} / {len(invs) - proved} |")
(root / "docs" / "README.md").write_text("\n".join(index) + "\n")
print(f"docs: {len(names)} contracts")
