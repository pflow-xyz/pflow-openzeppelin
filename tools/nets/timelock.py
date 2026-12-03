#!/usr/bin/env python3
"""nets/TimelockController.json: OpenZeppelin TimelockController (v5.1.0) as a pflow net.

State machine per operation id (timestamps[id]): 0 Unset -> now+delay Waiting/Ready -> 1 Done, or back to 0 by cancel.
The net takes the operation id as a binding (a net cannot hash). Role gating reuses the canonical AccessControl
actions verbatim (grant/revoke/renounce), as OZ's TimelockController is AccessControl. Batch variants are the same
transitions over a batch hash and are not modelled separately; the executed call's own effects are out of scope."""
import json
from common import *

ac = json.loads((root / "nets/AccessControl.json").read_text())["schema"]
R = {n: keccak_role(n) for n in ("PROPOSER_ROLE", "EXECUTOR_ROLE", "CANCELLER_ROLE")}
ZERO = '"' + ZERO32 + '"'

states = [
    {"id": "roles", "exported": True, "type": "map[bytes32]map[address]bool", "initial": {
        ZERO32: {"$timelock": True, "$admin": True},
        R["PROPOSER_ROLE"]: {"$proposer": True},
        R["CANCELLER_ROLE"]: {"$proposer": True},
        R["EXECUTOR_ROLE"]: {"$executor": True}}},
    {"id": "roleAdmin", "exported": True, "type": "map[bytes32]bytes32"},
    {"id": "timestamps", "exported": True, "type": "map[bytes32]uint256"},
    {"id": "minDelay", "exported": True, "type": "uint256", "initial": "$minDelay"},
    {"id": "timelock", "exported": True, "type": "address", "initial": "$timelock"},
]
acl_actions = [a for a in ac["actions"]]
acl_arcs = list(ac["arcs"])

ready_err = lambda n: {"error": "TimelockUnexpectedOperationState", "args": ["id", f"bytes32({n})"]}
actions = [
    {"id": "schedule", "access": "onlyRole(PROPOSER_ROLE)",
     "bindings": [{"name": "now", "type": "uint256", "source": "clock", "call": "block.timestamp"}],
     "guard": "timestamps[id] == 0 && delay >= minDelay && readyAt == now + delay",
     "errors": [dict(ready_err(1), clause=1), {"clause": 2, "error": "TimelockInsufficientDelay", "args": ["delay", "minDelay"]}],
     "event_id": "CallScheduled", "event_bindings": {"id": "id", "index": "0", "predecessor": "predecessor", "delay": "delay"}},
    {"id": "execute",
     "bindings": [{"name": "now", "type": "uint256", "source": "clock", "call": "block.timestamp"}],
     "guard": f"(hasRole(EXECUTOR_ROLE, address(0)) || hasRole(EXECUTOR_ROLE, caller)) && timestamps[id] > 1 && timestamps[id] <= now && (predecessor == {ZERO} || timestamps[predecessor] == 1) && current == timestamps[id]",
     "errors": [{"clause": 1, "error": "AccessControlUnauthorizedAccount", "args": ["caller", "EXECUTOR_ROLE"]},
                dict(ready_err(4), clause=2), dict(ready_err(4), clause=3),
                {"clause": 4, "error": "TimelockUnexecutedPredecessor", "args": ["predecessor"]}],
     "event_id": "CallExecuted", "event_bindings": {"id": "id", "index": "0"}},
    {"id": "cancel", "access": "onlyRole(CANCELLER_ROLE)",
     "guard": "timestamps[id] > 1 && current == timestamps[id]",
     "errors": [dict(ready_err(6), clause=1)],
     "event_id": "Cancelled", "event_bindings": {"id": "id"}},
    {"id": "updateDelay",
     "guard": "caller == timelock && current == minDelay",
     "errors": [{"clause": 1, "error": "TimelockUnauthorizedCaller", "args": ["caller"]}],
     "event_id": "MinDelayChange", "event_bindings": {"oldDuration": "current", "newDuration": "newDelay"}},
] + acl_actions
arcs = [
    {"source": "schedule", "target": "timestamps", "keys": ["id"], "value": "readyAt"},
    {"source": "timestamps", "target": "execute", "keys": ["id"], "value": "current"},
    {"source": "execute", "target": "timestamps", "keys": ["id"], "value": "1"},
    # a zero-weight read of timestamps[predecessor]: it moves nothing and types `predecessor` as bytes32
    {"source": "timestamps", "target": "execute", "keys": ["predecessor"], "value": "0"},
    {"source": "timestamps", "target": "cancel", "keys": ["id"], "value": "current"},
    {"source": "minDelay", "target": "updateDelay", "value": "current"},
    {"source": "updateDelay", "target": "minDelay", "value": "newDelay"},
] + acl_arcs

schema = {
    "name": "TimelockController", "version": "1.0.0", "states": states, "actions": actions, "arcs": arcs,
    "roles": [{"id": ZERO32, "name": "DEFAULT_ADMIN_ROLE"}] + [{"id": v, "name": k, "admin": ""} for k, v in R.items()],
    "genesis": [{"name": "minDelay", "type": "uint256"}, {"name": "timelock", "type": "address"},
                {"name": "admin", "type": "address"}, {"name": "proposer", "type": "address"}, {"name": "executor", "type": "address"}],
    "errors": ac["errors"] + [
        err("TimelockUnexpectedOperationState", ("operationId", "bytes32"), ("expectedStates", "bytes32")),
        err("TimelockInsufficientDelay", ("delay", "uint256"), ("minDelay", "uint256")),
        err("TimelockUnexecutedPredecessor", ("predecessorId", "bytes32")),
        err("TimelockUnauthorizedCaller", ("caller", "address"))],
    "events": ac["events"] + [
        event("CallScheduled", ("id", "bytes32", True), ("index", "uint256", True), ("predecessor", "bytes32", False), ("delay", "uint256", False)),
        event("CallExecuted", ("id", "bytes32", True), ("index", "uint256", True)),
        event("Cancelled", ("id", "bytes32", True)),
        event("MinDelayChange", ("oldDuration", "uint256", False), ("newDuration", "uint256", False))],
}
write("TimelockController", {"id": "pflow/TimelockController", "includes": [{"standard": "pflow/AccessControl", "links": []}],
    "title": "TimelockController: delayed, role-gated operations",
    "provenance": [UPSTREAM + " governance/TimelockController.sol: state machine, errors, check order"],
    "refs": ["https://docs.openzeppelin.com/contracts/5.x/api/governance#TimelockController"], "schema": schema})
