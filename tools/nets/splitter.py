#!/usr/bin/env python3
"""nets/PaymentSplitter.json: OpenZeppelin PaymentSplitter, FROM v4.9.6 (it was removed in v5.0), ERC-20 release.

Two payees with fixed shares (the constructor is the only way to add one). `release(account)` pays the account its
pending share of everything the splitter has received: total * shares / totalShares - already released. The claimed
`payment` is pinned to that formula by the guard. OZ reverts with require strings, modelled as Error(string).
ETH release is the same arithmetic over the ETH balance and is not modelled."""
import json
from common import *

states = [
    {"id": "payee1", "exported": True, "type": "address", "initial": "$payee1"},
    {"id": "payee2", "exported": True, "type": "address", "initial": "$payee2"},
    {"id": "shares", "exported": True, "type": "map[address]uint256", "initial": {"$payee1": "$shares1", "$payee2": "$shares2"}},
    {"id": "totalShares", "exported": True, "type": "uint256", "initial": "$totalShares"},
    {"id": "walletBalance", "exported": True, "type": "uint256"},
    {"id": "totalFunded", "exported": True, "type": "uint256"},
    {"id": "totalReleased", "exported": True, "type": "uint256"},
    {"id": "released", "exported": True, "type": "map[address]uint256"},
    {"id": "balances", "exported": True, "type": "map[address]uint256"},
]
E_ = lambda msg, n, id: {"clause": n, "error": id, "args": [f'"{msg}"']}
actions = [
    {"id": "fund", "guard": "amount >= 0", "event_id": "PaymentReceived", "event_bindings": {"amount": "amount"}},
    {"id": "release",
     "guard": "payment == (walletBalance + totalReleased) * shares[account] / totalShares - released[account] && shares[account] > 0 && payment != 0",
     "errors": [E_("PaymentSplitter: account has no shares", 2, "RequireNoShares"), E_("PaymentSplitter: account is not due payment", 3, "RequireNotDue")],
     "event_id": "ERC20PaymentReleased", "event_bindings": {"to": "account", "amount": "payment"}},
]
arcs = [
    {"source": "fund", "target": "walletBalance", "value": "amount"},
    {"source": "fund", "target": "totalFunded", "value": "amount"},
    {"source": "walletBalance", "target": "release", "value": "payment"},
    {"source": "release", "target": "totalReleased", "value": "payment"},
    {"source": "release", "target": "released", "keys": ["account"], "value": "payment"},
    {"source": "release", "target": "balances", "keys": ["account"], "value": "payment"},
    # a zero-weight read of shares[account]: it moves nothing and types `account` as an address
    {"source": "shares", "target": "release", "keys": ["account"], "value": "0"},
]
schema = {"name": "PaymentSplitter", "version": "1.0.0", "states": states, "actions": actions, "arcs": arcs,
    "genesis": [{"name": n, "type": t} for n, t in (("payee1", "address"), ("payee2", "address"), ("shares1", "uint256"), ("shares2", "uint256"), ("totalShares", "uint256"))],
    "errors": [dict(err("RequireNoShares", ("message", "string")), signature="Error(string)"), dict(err("RequireNotDue", ("message", "string")), signature="Error(string)")],
    "events": [event("PaymentReceived", ("amount", "uint256", False)), event("ERC20PaymentReleased", ("to", "address", False), ("amount", "uint256", False))]}
write("PaymentSplitter", {"id": "pflow/PaymentSplitter", "includes": [],
    "title": "PaymentSplitter (OpenZeppelin v4.9.6): pull payments in fixed shares",
    "provenance": ["OpenZeppelin Contracts v4.9.6 (MIT), commit dc44c9f1a4c3b10af99492eed84f83ed244203f6, finance/PaymentSplitter.sol: release, shares, errors. Removed upstream in v5.0."],
    "refs": ["https://docs.openzeppelin.com/contracts/4.x/api/finance#PaymentSplitter"], "schema": schema})
