/-!
# Sums over a keyed place

A mapped place `balances : address -> uint256` is a function `A -> Nat`; its token count is the sum over every key.
`A` is an arbitrary type with decidable equality whose elements are listed, without repetition, by `L`
(the hypotheses `Nodup L` and `forall a, a ∈ L` say `L` lists all of `A`, as the net's account set is finite).
Core Lean only.
-/
namespace PflowOz

def sumL {A : Type} (L : List A) (f : A → Nat) : Nat :=
  L.foldr (fun a acc => f a + acc) 0

def upd {A : Type} [DecidableEq A] (f : A → Nat) (a : A) (v : Nat) : A → Nat :=
  fun x => if x = a then v else f x

@[simp] theorem sumL_nil {A : Type} (f : A → Nat) : sumL [] f = 0 := rfl
@[simp] theorem sumL_cons {A : Type} (a : A) (L : List A) (f : A → Nat) :
    sumL (a :: L) f = f a + sumL L f := rfl

variable {A : Type} [DecidableEq A]

theorem upd_same (f : A → Nat) (a : A) (v : Nat) : upd f a v a = v := by simp [upd]
theorem upd_ne (f : A → Nat) (a x : A) (v : Nat) (h : x ≠ a) : upd f a v x = f x := by simp [upd, h]

/-- Changing the value at a key outside the list changes nothing. -/
theorem sumL_upd_of_not_mem (L : List A) (f : A → Nat) (a : A) (v : Nat) (h : a ∉ L) :
    sumL L (upd f a v) = sumL L f := by
  induction L with
  | nil => rfl
  | cons b L ih =>
    have hb : b ≠ a := fun e => h (e ▸ List.mem_cons_self)
    have hL : a ∉ L := fun m => h (List.mem_cons_of_mem _ m)
    rw [sumL_cons, sumL_cons, upd_ne f a b v hb, ih hL]

/-- **The one lemma:** a point update moves the sum by exactly the change at that key. -/
theorem sumL_upd (L : List A) (hnd : L.Nodup) (f : A → Nat) (a : A) (v : Nat) (ha : a ∈ L) :
    sumL L (upd f a v) + f a = sumL L f + v := by
  induction L with
  | nil => cases ha
  | cons b L ih =>
    have hnd' := List.nodup_cons.mp hnd
    cases List.mem_cons.mp ha with
    | inl e =>
      have hn : a ∉ L := by rw [e]; exact hnd'.1
      have h := sumL_upd_of_not_mem L f a v hn
      rw [sumL_cons, sumL_cons, ← e, upd_same, h]
      omega
    | inr hm =>
      have hb : b ≠ a := fun e => hnd'.1 (e ▸ hm)
      have h := ih hnd'.2 hm
      rw [sumL_cons, sumL_cons, upd_ne f a b v hb]
      omega

end PflowOz
