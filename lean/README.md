# Lean proofs

Core Lean only (no Mathlib), toolchain pinned in `lean-toolchain`. `make lean` checks the model against the nets, builds,
and fails on `sorryAx`.

| Net(s) | Invariant | Theorem |
|---|---|---|
| ERC20, ERC2612, ERC1363 | `sum(totalSupply) - sum(balances) = 0` | `PflowOz.sum_balances_eq_totalSupply` (and `balance_le_totalSupply`) |

**What "proved" covers.** `PflowOz/Token.lean` defines the net's effect on `balances` and `totalSupply` (`Step`: `move`, `mint`,
`burn`, `skip`) and `Reach` (from the empty marking), and proves the sum identity for every reachable state, over any finite
account set. The guards the net has beyond token availability (`to != address(0)`, roles, allowances) only restrict which
steps happen, so the proof quantifies over everything the arcs allow.

**What ties the Lean model to the net.** `lean/model.json` lists, per transition, how it touches `balances` and
`totalSupply`; `tools/check_lean_model.py` fails when the arcs in `nets/<Name>.json` differ from that list, so editing a
net without the proof is caught. This is a hand-written transcription checked mechanically, not Lean generated from the net:
the `pflow_lean` generator refuses nets with data places and guards, which these have (see the root README).

**Not proved.** The invariants of ERC721, ERC1155, ERC4626, VestingWallet and PaymentSplitter, and the lifecycle properties
of TimelockController and Governor, are *checked* (every state of the bounded reachability graph, every replayed step on real
OpenZeppelin, mutation-tested), not proved. `proofs/status.json` records which is which.
