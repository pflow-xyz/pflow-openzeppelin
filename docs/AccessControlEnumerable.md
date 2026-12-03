# AccessControlEnumerable

*AccessControlEnumerable: role-based access control with member enumeration*

Upstream: OpenZeppelin Contracts `v5.1.0` (MIT): `AccessControlEnumerable.sol`, `EnumerableSet.sol`.

Net: `nets/AccessControlEnumerable.json`, adapter contract `src/PflowAccessControlEnumerable.sol`, replayed by `test/generated/AccessControlEnumerableTraces.t.sol`.

## Places and transitions

| place | type |
|---|---|
| `roles` | `map[bytes32]map[address]bool` |
| `roleAdmin` | `map[bytes32]bytes32` |
| `roleMembers` | `map[bytes32]map[uint256]address` |
| `roleMemberCount` | `map[bytes32]uint256` |
| `roleMemberPositions` | `map[bytes32]map[address]uint256` |

| transition | access | guard |
|---|---|---|
| `grantRole` | `onlyRole(getRoleAdmin(role))` | `!hasRole(role, account) && index == roleMemberCount[role] + 1` |
| `revokeRole` | `onlyRole(getRoleAdmin(role))` | `hasRole(role, account) && index == roleMemberPositions[role][account] && count == roleMemberCount[role] && shift == roleMemberCount[role] - index && ((index == count && moved == address(0)) \|\| (index != count && moved == roleMembers[role][count]))` |
| `renounceRole` |  | `callerConfirmation == caller && hasRole(role, callerConfirmation) && index == roleMemberPositions[role][callerConfirmation] && count == roleMemberCount[role] && shift == roleMemberCount[role] - index && ((index == count && moved == address(0)) \|\| (index != count && moved == roleMembers[role][count]))` |

## Invariants

None derived (see the notes above).

## Conformance

- 8 traces, 57 of 63 steps replayed on real OpenZeppelin; 4 seeded bugs, every one caught.
- Where OZ and the net differ: [docs/divergences/AccessControlEnumerable.md](divergences/AccessControlEnumerable.md).
