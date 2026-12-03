#!/usr/bin/env python3
"""nets/VestingWallet.json: OpenZeppelin VestingWallet + VestingWalletCliff (v5.1.0), ERC-20 release.

One token. Places: the wallet's token balance, what it released, the total ever funded, the beneficiary's
(and anyone's) token balances, and the schedule (start, duration, cliff: immutable). `release` carries the
amount, and the guard pins it to OZ's own formula (cliff, then linear, then everything at `end`) over the
clock binding `now`. ETH release is the same arithmetic over the wallet's ETH balance and is not modelled.
Ownable (the beneficiary) is the canonical net's actions, composed in."""
import json
from common import *

own = json.loads((root / "nets/Ownable.json").read_text())["schema"]
states = [
    {"id": "owner", "exported": True, "type": "address", "initial": "$beneficiary"},
    {"id": "walletBalance", "exported": True, "type": "uint256"},
    {"id": "released", "exported": True, "type": "uint256"},
    {"id": "totalFunded", "exported": True, "type": "uint256"},
    {"id": "balances", "exported": True, "type": "map[address]uint256"},
    {"id": "start", "exported": True, "type": "uint256", "initial": "$start"},
    {"id": "duration", "exported": True, "type": "uint256", "initial": "$duration"},
    {"id": "cliff", "exported": True, "type": "uint256", "initial": "$cliff"},
]
clock = {"name": "now", "type": "uint256", "source": "clock", "call": "block.timestamp"}
actions = [
    {"id": "fund", "guard": "amount >= 0", "event_id": "Transfer", "event_bindings": {"to": "address(0)", "value": "amount"}},
    {"id": "release", "bindings": [clock],
     "guard": "to == owner && ((now < cliff && amount == 0) || (now >= start + duration && amount == walletBalance) || (now >= cliff && now < start + duration && amount == (walletBalance + released) * (now - start) / duration - released))",
     "event_id": "ERC20Released", "event_bindings": {"amount": "amount"}},
] + [a for a in own["actions"]]
arcs = [
    {"source": "fund", "target": "walletBalance", "value": "amount"},
    {"source": "fund", "target": "totalFunded", "value": "amount"},
    {"source": "walletBalance", "target": "release", "value": "amount"},
    {"source": "release", "target": "released", "value": "amount"},
    {"source": "release", "target": "balances", "keys": ["to"], "value": "amount"},
] + list(own["arcs"])
schema = {"name": "VestingWallet", "version": "1.0.0", "states": states, "actions": actions, "arcs": arcs,
    "genesis": [{"name": n, "type": t} for n, t in (("beneficiary", "address"), ("start", "uint256"), ("duration", "uint256"), ("cliff", "uint256"))],
    "errors": own["errors"], "events": own["events"] + [event("ERC20Released", ("amount", "uint256", False)), event("Transfer", ("to", "address", True), ("value", "uint256", False))]}
write("VestingWallet", {"id": "pflow/VestingWallet", "includes": [{"standard": "pflow/Ownable", "links": []}],
    "title": "VestingWallet (+Cliff): linear token vesting to a beneficiary",
    "provenance": [UPSTREAM + " finance/VestingWallet.sol and VestingWalletCliff.sol: schedule, release, ownership"],
    "refs": ["https://docs.openzeppelin.com/contracts/5.x/api/finance#VestingWallet"], "schema": schema})
