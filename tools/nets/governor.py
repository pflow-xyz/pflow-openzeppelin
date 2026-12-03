#!/usr/bin/env python3
"""nets/Governor.json: OpenZeppelin Governor + GovernorSettings + GovernorCountingSimple + GovernorVotes (v5.1.0), a SUBSET.

In scope: propose, castVote, cancel (by the proposer, while Pending) and execute, with OZ's state function
(Pending/Active/Canceled/Defeated/Succeeded/Executed), its check order and custom errors, simple counting
(For/Against/Abstain, quorum counts For + Abstain, success is For > Against), a proposal threshold and a fixed quorum.
Out of scope, and why: queue/Queued/Expired (they exist only with a timelock extension: without one OZ's `queue`
reverts GovernorQueueNotImplemented and Succeeded goes straight to Executed), castVoteBySig / castVoteWithReason
(the same transition plus a signature or a string), voting power itself (an ERC20Votes with delegation and
checkpoints is another stateful contract: here the weight and the proposer's votes are bindings the net takes as
given, like a view binding), the fractional quorum, relay and onlyGovernance self-calls, and batched actions.
The proposal id is a binding (a net cannot hash). Time is the clock binding `now`, the block number."""
import json
from common import *

M = lambda t: f"map[uint256]{t}"
states = [
    {"id": "votingDelay", "exported": True, "type": "uint256", "initial": "$votingDelay"},
    {"id": "votingPeriod", "exported": True, "type": "uint256", "initial": "$votingPeriod"},
    {"id": "proposalThreshold", "exported": True, "type": "uint256", "initial": "$proposalThreshold"},
    {"id": "quorumVotes", "exported": True, "type": "uint256", "initial": "$quorumVotes"},
    {"id": "proposer", "exported": True, "type": M("address")},
    {"id": "snapshot", "exported": True, "type": M("uint256")},
    {"id": "deadline", "exported": True, "type": M("uint256")},
    {"id": "executed", "exported": True, "type": M("bool")},
    {"id": "canceled", "exported": True, "type": M("bool")},
    {"id": "forVotes", "exported": True, "type": M("uint256")},
    {"id": "againstVotes", "exported": True, "type": M("uint256")},
    {"id": "abstainVotes", "exported": True, "type": M("uint256")},
    {"id": "hasVoted", "exported": True, "type": "map[uint256]map[address]bool"},
]
clock = {"name": "now", "type": "uint256", "source": "clock", "call": "block.number"}
ST = lambda bitmap, clause: {"clause": clause, "error": "GovernorUnexpectedProposalState", "args": ["id", "py:gstate(m, b['id'], b['now'])", f"bytes32({bitmap})"]}
NONEXISTENT = lambda clause: {"clause": clause, "error": "GovernorNonexistentProposal", "args": ["id"]}
actions = [
    {"id": "propose", "bindings": [clock],
     "guard": "(proposalThreshold == 0 || proposerVotes >= proposalThreshold) && snapshot[id] == 0 && snapNew == now + votingDelay && deadNew == snapNew + votingPeriod",
     "errors": [{"clause": 1, "error": "GovernorInsufficientProposerVotes", "args": ["caller", "proposerVotes", "proposalThreshold"]},
                {"clause": 2, "error": "GovernorUnexpectedProposalState", "args": ["id", "py:gstate(m, b['id'], b['now'])", "bytes32(0)"]}],
     "event_id": "ProposalCreated", "event_bindings": {"proposalId": "id", "proposer": "caller", "voteStart": "snapNew", "voteEnd": "deadNew"}},
    {"id": "castVote", "bindings": [clock],
     "guard": "snapshot[id] > 0 && !executed[id] && !canceled[id] && now > snapshot[id] && now <= deadline[id] && !hasVoted[id][caller] && support <= 2 && ((support == 0 && wAgainst == weight && wFor == 0 && wAbstain == 0) || (support == 1 && wFor == weight && wAgainst == 0 && wAbstain == 0) || (support == 2 && wAbstain == weight && wFor == 0 && wAgainst == 0))",
     "errors": [NONEXISTENT(1)] + [ST(2, c) for c in (2, 3, 4, 5)] + [
                {"clause": 6, "error": "GovernorAlreadyCastVote", "args": ["caller"]},
                {"clause": 7, "error": "GovernorInvalidVoteType", "args": []}],
     "event_id": "VoteCast", "event_bindings": {"voter": "caller", "proposalId": "id", "support": "support", "weight": "weight"}},
    {"id": "cancel", "bindings": [clock],
     "guard": "snapshot[id] > 0 && !executed[id] && !canceled[id] && now <= snapshot[id] && caller == proposer[id]",
     "errors": [NONEXISTENT(1)] + [ST(1, c) for c in (2, 3, 4)] + [{"clause": 5, "error": "GovernorOnlyProposer", "args": ["caller"]}],
     "event_id": "ProposalCanceled", "event_bindings": {"proposalId": "id"}},
    {"id": "execute", "bindings": [clock],
     "guard": "snapshot[id] > 0 && !executed[id] && !canceled[id] && now > deadline[id] && quorumVotes <= forVotes[id] + abstainVotes[id] && forVotes[id] > againstVotes[id]",
     "errors": [NONEXISTENT(1)] + [ST(48, c) for c in (2, 3, 4, 5, 6)],
     "event_id": "ProposalExecuted", "event_bindings": {"proposalId": "id"}},
]
arcs = [
    {"source": "propose", "target": "snapshot", "keys": ["id"], "value": "snapNew"},
    {"source": "propose", "target": "deadline", "keys": ["id"], "value": "deadNew"},
    {"source": "propose", "target": "proposer", "keys": ["id"], "value": "caller"},
    {"source": "castVote", "target": "hasVoted", "keys": ["id", "caller"], "value": "true"},
    {"source": "castVote", "target": "forVotes", "keys": ["id"], "value": "wFor"},
    {"source": "castVote", "target": "againstVotes", "keys": ["id"], "value": "wAgainst"},
    {"source": "castVote", "target": "abstainVotes", "keys": ["id"], "value": "wAbstain"},
    {"source": "cancel", "target": "canceled", "keys": ["id"], "value": "true"},
    {"source": "execute", "target": "executed", "keys": ["id"], "value": "true"},
    # zero-weight reads: they move nothing and type `id` as uint256 where no arc keys it
    {"source": "snapshot", "target": "castVote", "keys": ["id"], "value": "0"},
    {"source": "snapshot", "target": "cancel", "keys": ["id"], "value": "0"},
    {"source": "snapshot", "target": "execute", "keys": ["id"], "value": "0"},
]
schema = {"name": "Governor", "version": "1.0.0", "states": states, "actions": actions, "arcs": arcs,
    "genesis": [{"name": n, "type": "uint256"} for n in ("votingDelay", "votingPeriod", "proposalThreshold", "quorumVotes")],
    "errors": [err("GovernorNonexistentProposal", ("proposalId", "uint256")),
               err("GovernorUnexpectedProposalState", ("proposalId", "uint256"), ("current", "uint8"), ("expectedStates", "bytes32")),
               err("GovernorInsufficientProposerVotes", ("proposer", "address"), ("votes", "uint256"), ("threshold", "uint256")),
               err("GovernorAlreadyCastVote", ("voter", "address")), err("GovernorInvalidVoteType"), err("GovernorOnlyProposer", ("account", "address"))],
    "events": [event("ProposalCreated", ("proposalId", "uint256", False), ("proposer", "address", False), ("voteStart", "uint256", False), ("voteEnd", "uint256", False)),
               event("VoteCast", ("voter", "address", True), ("proposalId", "uint256", False), ("support", "uint8", False), ("weight", "uint256", False)),
               event("ProposalCanceled", ("proposalId", "uint256", False)), event("ProposalExecuted", ("proposalId", "uint256", False))]}
write("Governor", {"id": "pflow/Governor", "includes": [],
    "title": "Governor (subset): propose, vote, cancel, execute with simple counting",
    "provenance": [UPSTREAM + " governance/Governor.sol, extensions/GovernorCountingSimple.sol, GovernorSettings.sol, GovernorVotes.sol: state function, check order, errors"],
    "refs": ["https://docs.openzeppelin.com/contracts/5.x/api/governance#Governor"], "schema": schema})
