import PflowOz.Sums

/-!
# ERC-20 family: `sum(totalSupply) - sum(balances) = 0`

The invariant `pflow-rs`'s `invariants::derive` finds in `nets/ERC20.json` (and in `ERC2612` and `ERC1363`, which add
transitions that do not touch these two places). Here it is proved for every reachable state of the net's effect on
`balances` and `totalSupply`.

What is modelled (`lean/model.json` lists it; `tools/check_lean_model.py` checks the list against the nets' arcs):
* `move src dst v`: `transfer`, `transferFrom`, `transferAndCall`, `transferFromAndCall`. The net takes `v` from
  `balances[src]` (enabled only when `balances[src] >= v`) and adds `v` to `balances[dst]`. `src = dst` is allowed.
* `mint to v` (the net's `mint`): adds `v` to `balances[to]` and to `totalSupply`.
* `burn who v` (the net's `burn`): takes `v` from `balances[who]` and from `totalSupply` (both must hold `v`).
* every other transition (`approve`, `permit`, `grantRole`, ...) does not touch these two places: `skip`.

The guards the net has beyond token availability (`to != address(0)`, roles, allowances) only *restrict* which of
these steps happen, so they cannot break the invariant: the proof quantifies over every step the arcs allow.
-/
namespace PflowOz

variable {A : Type} [DecidableEq A]

structure St (A : Type) where
  bal : A → Nat
  ts : Nat

inductive Step : St A → St A → Prop
  | skip (s : St A) : Step s s
  | move (s : St A) (src dst : A) (v : Nat) (h : v ≤ s.bal src) :
      Step s ⟨upd (upd s.bal src (s.bal src - v)) dst ((upd s.bal src (s.bal src - v)) dst + v), s.ts⟩
  | mint (s : St A) (to : A) (v : Nat) :
      Step s ⟨upd s.bal to (s.bal to + v), s.ts + v⟩
  | burn (s : St A) (who : A) (v : Nat) (hb : v ≤ s.bal who) (ht : v ≤ s.ts) :
      Step s ⟨upd s.bal who (s.bal who - v), s.ts - v⟩

/-- Reachability from the net's initial marking: no tokens anywhere. -/
inductive Reach : St A → Prop
  | init : Reach ⟨fun _ => 0, 0⟩
  | step {s t : St A} : Reach s → Step s t → Reach t

theorem sum_balances_eq_totalSupply (L : List A) (hnd : L.Nodup) (hall : ∀ a : A, a ∈ L)
    {s : St A} (hs : Reach s) : sumL L s.bal = s.ts := by
  induction hs with
  | init =>
    show sumL L (fun _ => 0) = 0
    clear hnd hall
    induction L with
    | nil => rfl
    | cons a L ih => simp [ih]
  | @step s t _ st ih =>
    cases st with
    | skip => exact ih
    | move src dst v h =>
      have h1 := sumL_upd L hnd s.bal src (s.bal src - v) (hall src)
      have h2 := sumL_upd L hnd (upd s.bal src (s.bal src - v)) dst
        ((upd s.bal src (s.bal src - v)) dst + v) (hall dst)
      simp only at ih ⊢
      omega
    | mint to v =>
      have h1 := sumL_upd L hnd s.bal to (s.bal to + v) (hall to)
      simp only at ih ⊢
      omega
    | burn who v hb ht =>
      have h1 := sumL_upd L hnd s.bal who (s.bal who - v) (hall who)
      simp only at ih ⊢
      omega

/-- Corollary: no account holds more than the supply. -/
theorem balance_le_totalSupply (L : List A) (hnd : L.Nodup) (hall : ∀ a : A, a ∈ L)
    {s : St A} (hs : Reach s) (a : A) : s.bal a ≤ s.ts := by
  have h := sum_balances_eq_totalSupply L hnd hall hs
  have h2 := sumL_upd L hnd s.bal a 0 (hall a)
  have : sumL L (upd s.bal a 0) ≥ 0 := Nat.zero_le _
  omega

end PflowOz
