**What the net models.** The lifecycle of an operation, keyed by its id: `timestamps[id]` is 0 (Unset), `now + delay`
(Waiting until `now` reaches it, then Ready) or 1 (Done). `schedule` (PROPOSER), `execute` (EXECUTOR, or anyone once
`address(0)` holds EXECUTOR_ROLE), `cancel` (CANCELLER, only while Waiting or Ready) and `updateDelay` (only the timelock
itself) are transitions; role administration is the canonical AccessControl net's `grantRole`, `revokeRole` and
`renounceRole`, composed in. Time is the clock binding `now` (`block.timestamp`); the test does `vm.warp` before the step.

**Modelling assumptions.**
- *Operation ids are bindings.* A net cannot hash. `src/PflowTimelock.sol` overrides `hashOperation` (a `pure` function)
  to return the salt, so the id the net names is the id OZ stores and OZ's own errors carry it. This is the only change
  to OZ's code; the id derivation `keccak256(abi.encode(target, value, data, predecessor, salt))` is not modelled.
  One consequence: here the predecessor is not part of an operation's identity, so `execute` takes the predecessor that
  the caller names, as the net does. In production a different predecessor is a different id.
- *The timelock acts as an account.* `updateDelay` needs `msg.sender == address(this)`. The net has an account
  `timelock` and the test deploys OZ's contract at that address (`deployCodeTo`) so `prank(timelock)` is the contract
  calling itself, which is what an executed operation does.
- *Block timestamps are at least 2.* `timestamps[id] == 1` means Done, so `now + delay == 1` would schedule a Done
  operation. The clock domain starts at 2, as on every real chain. (The net and OZ agree even at 1.)

**What it leaves out.** `scheduleBatch` / `executeBatch` (the same transitions over a batch hash and per-call loop),
the executed call itself (its success, its revert, ETH value and reentrancy: the net says when an operation may run,
not what it does) and the ERC-721/1155 receiver hooks.

**Invariants.** None is derived: the effect of each transition on `timestamps` is a binding, so the incidence null
space is empty. The properties that matter are lifecycle safety (an operation runs once; Done never goes back; a
pending operation cancels, a done one does not; the delay is enforced; the predecessor must be done), and the
trace oracle plus mutants carry those: each is a seeded bug that a replayed trace catches. They are *checked*, not proved.

**Findings.** None beyond the ACL no-op classes inherited from AccessControl (`noop-grant`, `noop-revoke`,
`noop-renounce`): OZ's TimelockController is AccessControl and grants or revokes silently when nothing changes.
