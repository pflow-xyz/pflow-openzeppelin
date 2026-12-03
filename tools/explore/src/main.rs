//! `explore <Name>`: nets/<Name>.json (+ nets/<Name>.explore.json) -> conformance/<Name>.json.
//!
//! The same procedure pflow-rs's `gen_conformance` runs for the canonical standards
//! (docs/conformance-v6.md), run on a net of ours: build the bounded reachability graph
//! with `standards::bounded::explore`, cut traces with `bounded::select`, derive the
//! P-invariants with `invariants::derive` and require every explored state to satisfy the
//! sums. The output has exactly the shape tools/import_pflow.py writes for the canonical
//! nets, so tools/gen_trace_tests.py reads both alike. Deterministic: no clock, no rng
//! beyond the explorer's own fixed seeds.

use std::{collections::BTreeMap, env, fs, path::PathBuf};

use pflow_tokenmodel::firing::{self, Bindings, Marking, Net};
use pflow_tokenmodel::invariants;
use pflow_tokenmodel::schema::Schema;
use pflow_tokenmodel::standards::bounded::{self, Bounds, Outcome};
use pflow_tokenmodel::standards::enumerate::Domain;
use serde_json::{json, Value};

const ZERO: &str = "0x0000000000000000000000000000000000000000";

fn steps_of(v: &Vec<Value>) -> Vec<Value> { v.clone() }
fn m_of(steps: &Vec<Value>, genesis: &Marking) -> Marking {
    steps.last().map(|s| serde_json::from_value(s["marking"].clone()).unwrap()).unwrap_or_else(|| genesis.clone())
}

fn leak(s: &str) -> &'static str {
    Box::leak(s.to_string().into_boxed_str())
}

fn strs(v: &Value, k: &str) -> Vec<String> {
    v[k].as_array().unwrap_or(&vec![]).iter().map(|x| x.as_str().unwrap().to_string()).collect()
}

fn ints(v: &Value, k: &str) -> Vec<i64> {
    v[k].as_array().unwrap_or(&vec![]).iter().map(|x| x.as_i64().unwrap()).collect()
}

fn num(x: i128) -> Value {
    i64::try_from(x).map(Value::from).unwrap_or_else(|_| json!(x.to_string()))
}

fn main() {
    let name = env::args().nth(1).expect("usage: explore <Name>");
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..");
    let net_doc: Value = serde_json::from_str(&fs::read_to_string(root.join(format!("nets/{name}.json"))).unwrap()).unwrap();
    let cfg: Value = serde_json::from_str(&fs::read_to_string(root.join(format!("nets/{name}.explore.json"))).unwrap()).unwrap();
    let id = net_doc["id"].as_str().unwrap().to_string();
    let mut schema: Schema = serde_json::from_value(net_doc["schema"].clone()).expect("schema");
    if let Some(g) = cfg.get("genesis") {
        let args: BTreeMap<String, Value> = g.as_object().unwrap().iter().map(|(k, v)| (k.clone(), v.clone())).collect();
        schema = schema.instantiate(&args).expect("instantiate");
    }
    let net = Net::new(schema);
    let genesis: Marking = firing::canonical(
        &net.schema,
        &net.schema.states.iter().filter_map(|s| s.initial.clone().map(|v| (s.id.clone(), v))).collect(),
    );

    let invs = invariants::derive(&net.schema, &genesis);
    let mut traces = vec![];
    let mut graphs = vec![];
    let mut refuted: BTreeMap<String, Value> = BTreeMap::new();
    for tier in cfg["tiers"].as_array().unwrap() {
        let dom = Domain {
            name: leak(tier["name"].as_str().unwrap()),
            callers: strs(tier, "callers"),
            accounts: strs(tier, "accounts"),
            ints: ints(tier, "ints"),
            small_limit: tier["small_limit"].as_i64().unwrap_or(6),
            clocks: ints(tier, "clocks"),
        };
        let bounds = Bounds {
            depth: tier["depth"].as_u64().unwrap() as usize,
            beam: tier["beam"].as_u64().unwrap() as usize,
            cap: tier["cap"].as_u64().unwrap() as usize,
        };
        // Transactions a backend cannot send (conformance v6 `not_a_call`, as pflow-rs's gen_conformance classes them):
        // the zero address as the caller (no key signs for it), a negative value for a uint, a clock outside
        // 0..=18_446_744_073 (a Unix time a block cannot carry).
        let schema_ref = &net.schema;
        let classify = |t: &str, b: &Bindings, _m: &Marking, _o: &Outcome| -> Vec<String> {
            let mut out = vec![];
            if b.get("caller") == Some(&json!(ZERO)) { out.push("zero_caller".to_string()); }
            if b.values().any(|v| v.as_i64().is_some_and(|i| i < 0) || v.as_array().is_some_and(|xs| xs.iter().any(|x| x.as_i64().is_some_and(|i| i < 0)))) { out.push("negative_uint".to_string()); }
            if let Some(a) = schema_ref.action_by_id(t) {
                let bad = a.bindings.iter().filter(|d| d.source == pflow_tokenmodel::schema::BindingSource::Clock)
                    .any(|d| b.get(&d.name).and_then(Value::as_i64).is_some_and(|x| !(0..=18_446_744_073).contains(&x)));
                if bad { out.push("timestamp_range".to_string()); }
            }
            out
        };
        let mut steps_total = 0;
        let mut roots: Vec<(String, Vec<Value>, Marking)> = vec![("".to_string(), vec![], genesis.clone())];
        for pf in cfg["prefixes"].as_array().unwrap_or(&vec![]) {
            let mut m = genesis.clone();
            let mut steps = vec![];
            for st in pf["steps"].as_array().unwrap() {
                let a = st["transition"].as_str().unwrap();
                let b: Bindings = serde_json::from_value(st["bindings"].clone()).unwrap();
                let next = firing::propose_firing(&net, &m, a, &b, &firing::Native)
                    .unwrap_or_else(|v| panic!("prefix {} step {a}: the net refuses it: {:?} at {}", pf["name"], v.kind, v.at));
                steps.push(json!({"transition": a, "bindings": b, "expect": {"valid": true}, "marking": next}));
                m = next;
            }
            roots.push((pf["name"].as_str().unwrap().to_string(), steps, m));
            // Probes: transactions after the prefix whose verdict, valid or refused, is whatever the net says.
            // They are emitted as one trace of their own, so a state the beam never samples is still asserted.
            let mut probe_steps = steps_of(&roots.last().unwrap().1);
            let mut pm = m_of(&roots.last().unwrap().1, &genesis);
            for st in pf["probes"].as_array().unwrap_or(&vec![]) {
                let a = st["transition"].as_str().unwrap();
                let b: Bindings = serde_json::from_value(st["bindings"].clone()).unwrap();
                match firing::propose_firing(&net, &pm, a, &b, &firing::Native) {
                    Ok(next) => { probe_steps.push(json!({"transition": a, "bindings": b, "expect": {"valid": true}, "marking": next})); pm = next; }
                    Err(v) => {
                        let mut step = json!({"transition": a, "bindings": b});
                        step["expect"] = if v.error.is_empty() { json!({"valid": false, "violation": v.kind.as_str(), "at": v.at}) }
                                         else { json!({"valid": false, "violation": v.kind.as_str(), "at": v.at, "error": v.error}) };
                        probe_steps.push(step);
                    }
                }
            }
            if !pf["probes"].as_array().map_or(true, |x| x.is_empty()) {
                steps_total += probe_steps.len();
                traces.push(json!({"name": format!("{}/{}/probe-{}", name, dom.name, pf["name"].as_str().unwrap()), "net": id, "tier": dom.name, "initial": genesis, "steps": probe_steps}));
            }
        }
        let mut tier_states = 0; let mut tier_edges = 0; let mut tier_valid = 0; let mut tier_traces = 0;
        let (mut offered, mut hit, mut missing_all, mut complete_all, mut excluded) = (0, 0, vec![], true, 0);
        for (rname, prefix, start) in &roots {
        let g = bounded::explore(&net, start, &dom, bounds, &classify);
        for n in &g.nodes {
            for inv in &invs {
                if !invariants::holds(inv, &n.marking) {
                    assert!(inv.terms.iter().any(|t| t.count), "{id}: invariant {} fails in {:?}", inv.display(), n.marking);
                    refuted.entry(inv.id.clone()).or_insert_with(|| json!({"net": id, "id": inv.id, "text": inv.display(), "tier": dom.name,
                        "value_in_counterexample": num(invariants::eval(inv, &n.marking))}));
                }
            }
        }
        let budget = if rname.is_empty() { tier["budget"].as_u64().unwrap() as usize } else { tier["prefix_budget"].as_u64().unwrap_or(12) as usize };
        let sel = bounded::select(&g, budget.max(if rname.is_empty() { 4 * net.schema.actions.len() } else { 0 }), tier["maxlen"].as_u64().unwrap() as usize);
        for (n, trace) in sel.traces.iter().enumerate() {
            let mut steps = prefix.clone();
            for &(ni, ei) in trace {
                let e = &g.nodes[ni].edges[ei];
                let mut step = json!({"transition": e.action, "bindings": e.bindings});
                match &e.outcome {
                    Outcome::Valid(m) => {
                        step["expect"] = json!({"valid": true});
                        step["marking"] = json!(m);
                    }
                    Outcome::Refused { kind, at, error } => {
                        step["expect"] = if error.is_empty() {
                            json!({"valid": false, "violation": kind, "at": at})
                        } else {
                            json!({"valid": false, "violation": kind, "at": at, "error": error})
                        };
                        if !e.classes.is_empty() { step["not_a_call"] = json!(e.classes); }
                    }
                }
                steps.push(step);
            }
            steps_total += steps.len();
            let tname = if rname.is_empty() { format!("{}/{}/{n:02}", name, dom.name) } else { format!("{}/{}/{}/{n:02}", name, dom.name, rname) };
            traces.push(json!({"name": tname, "net": id, "tier": dom.name, "initial": genesis, "steps": steps}));
        }
        tier_states += g.nodes.len(); tier_edges += g.edge_count(); tier_valid += g.valid_count(); tier_traces += sel.traces.len();
        offered += sel.keys_offered; hit += sel.keys_covered; excluded += g.excluded; complete_all &= g.complete;
        missing_all.extend(sel.outcomes_missing.iter().map(|m| json!(m)));
        eprintln!("{id} [{}{}{}] {} states, {} edges ({} valid), complete={}, outcomes {}/{}, {} traces",
            dom.name, if rname.is_empty() {""} else {" +"}, rname, g.nodes.len(), g.edge_count(), g.valid_count(), g.complete,
            sel.outcomes_offered - sel.outcomes_missing.len(), sel.outcomes_offered, sel.traces.len());
        }
        graphs.push(json!({
            "net": id, "tier": dom.name, "states": tier_states, "edges": tier_edges, "valid_edges": tier_valid,
            "complete": complete_all, "invariants_checked": tier_states * invs.len(), "valid_edges_not_a_call": excluded,
            "outcomes_missing": missing_all, "coverage_keys": offered, "coverage_keys_hit": hit,
            "roots": roots.len(), "traces": tier_traces, "steps": steps_total,
        }));
    }
    let invariants_json: Vec<Value> = invs.iter().filter(|i| !refuted.contains_key(&i.id)).map(|inv| json!({
        "net": id, "id": inv.id, "text": inv.display(),
        "terms": inv.terms.iter().map(|t| json!({"place": t.place, "weight": t.weight, "agg": if t.count {"count"} else {"sum"}})).collect::<Vec<_>>(),
        "total": num(inv.total),
        "basis": if inv.terms.iter().any(|t| t.count) { "incidence, counting entries: assumes the guards make each set and clear change presence; held by every explored state" }
                 else { "incidence: the integer null space of the transitions' effects on the places' sums" },
    })).collect();
    let out = json!({
        "net": id, "conformance_version": 6, "traces": traces, "invariants": invariants_json, "trace_bounds": graphs,
        "invariants_refuted": refuted.values().collect::<Vec<_>>(),
        "initial_markings": [{"net": id, "marking": genesis}],
    });
    fs::write(root.join(format!("conformance/{name}.json")), serde_json::to_string_pretty(&sorted(out)).unwrap() + "\n").unwrap();
}

/// Sort object keys, as tools/import_pflow.py does (json.dumps(sort_keys=True)).
fn sorted(v: Value) -> Value {
    match v {
        Value::Object(m) => Value::Object(m.into_iter().map(|(k, v)| (k, sorted(v))).collect::<BTreeMap<_, _>>().into_iter().collect()),
        Value::Array(a) => Value::Array(a.into_iter().map(sorted).collect()),
        o => o,
    }
}
