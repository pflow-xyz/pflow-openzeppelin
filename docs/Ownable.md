# Ownable

*Ownable: single-owner access control*

Upstream: OpenZeppelin Contracts `v5.1.0` (MIT): `Ownable.sol`.

Net: `nets/Ownable.json`, adapter contract `src/PflowOwnable.sol`, replayed by `test/generated/OwnableTraces.t.sol`.

## Places and transitions

| place | type |
|---|---|
| `owner` | `address` |

| transition | access | guard |
|---|---|---|
| `transferOwnership` | `onlyOwner` | `newOwner != address(0)` |
| `renounceOwnership` | `onlyOwner` |  |

## Invariants

None derived (see the notes above).

## Conformance

- 4 traces, 14 of 18 steps replayed on real OpenZeppelin; 3 seeded bugs, every one caught.
- Where OZ and the net differ: [docs/divergences/Ownable.md](divergences/Ownable.md).
