**A subset, on purpose.** In scope: `propose`, `castVote`, `cancel` (by the proposer, while Pending) and `execute`,
with OZ's state function (Pending, Active, Canceled, Defeated, Succeeded, Executed), its order of checks and its custom
errors, `GovernorCountingSimple` (For / Against / Abstain; quorum counts For + Abstain; success is For > Against),
`GovernorSettings` (voting delay, voting period, proposal threshold) and `GovernorVotes`. Time is the clock binding
`now`, the block number (OZ's default for `ERC20Votes`).

Out of scope, and why:
- *Queued and Expired.* They exist only with a timelock extension. Without one, OZ's `queue` reverts
  `GovernorQueueNotImplemented` and Succeeded goes straight to Executed. A `GovernorTimelockControl` net composed with the
  TimelockController net is the next step.
- *Voting power.* An `ERC20Votes` token with delegation and checkpoints is another stateful contract. Here the weight
  and the proposer's votes are bindings the net takes as given (like a view binding), and the test token reports them.
- *The fractional quorum* (`GovernorVotesQuorumFraction`: a function of total supply at the snapshot): the quorum here
  is a constant. `castVoteBySig` / `castVoteWithReason` (the same transition plus a signature or a string), relay,
  `onlyGovernance` self-calls, and proposals of more than one action.

**Modelling assumptions.**
- The proposal id is a binding. `src/PflowGovernor.sol` overrides `hashProposal` (a `pure` function) to return the id the
  test put in `calldatas[0]`. Everything else is OZ's code.
- Blocks start at 1: at block 0, `propose` computes `clock() - 1` and OZ panics, a case the net does not describe.
- Snapshot and deadline are bindings pinned to `now + votingDelay` and `snapshot + votingPeriod`; the weight split into
  For / Against / Abstain is pinned by `support`.

**Invariants.** None is derived (each transition's effect is a binding). The properties that matter are state-machine
safety: Pending ends at the snapshot block, Active at the deadline block, a voter votes once, a tie does not pass, quorum
counts For and Abstain, cancel is the proposer's and only while Pending, a defeated proposal cannot execute. The trace
oracle replays them, including both boundary blocks, and each is a seeded bug a replayed trace catches. *Checked*, not proved.

**Findings.** None in OZ. The net found one boundary worth stating: a proposal is Pending *through* its snapshot block
(`snapshot >= now`) and Active *through* its deadline block (`deadline >= now`), so voting starts the block after the
snapshot and the last voting block is the deadline itself.
