# AccessControl

*AccessControl: role-based access control*

Upstream: OpenZeppelin Contracts `v5.1.0` (MIT): `AccessControl.sol`.

Net: `nets/AccessControl.json`, adapter contract `src/PflowAccessControl.sol`, replayed by `test/generated/AccessControlTraces.t.sol`.

## Places and transitions

| place | type |
|---|---|
| `roles` | `map[bytes32]map[address]bool` |
| `roleAdmin` | `map[bytes32]bytes32` |

| transition | access | guard |
|---|---|---|
| `grantRole` | `onlyRole(getRoleAdmin(role))` | `!hasRole(role, account)` |
| `revokeRole` | `onlyRole(getRoleAdmin(role))` | `hasRole(role, account)` |
| `renounceRole` |  | `callerConfirmation == caller && hasRole(role, callerConfirmation)` |

## Invariants

None derived (see the notes above).

## Conformance

- 6 traces, 30 of 36 steps replayed on real OpenZeppelin; 3 seeded bugs, every one caught.
- Where OZ and the net differ: [docs/divergences/AccessControl.md](divergences/AccessControl.md).
