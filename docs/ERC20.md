# ERC20

*ERC-20: Token Standard (OpenZeppelin ERC20 + ERC20Burnable, minting by MINTER_ROLE)*

Upstream: OpenZeppelin Contracts `v5.1.0` (MIT): `AccessControl.sol`, `ERC20.sol`, `ERC20Burnable.sol`.

Net: `nets/ERC20.json`, adapter contract `src/PflowERC20.sol`, replayed by `test/generated/ERC20Traces.t.sol`.

## Places and transitions

| place | type |
|---|---|
| `roles` | `map[bytes32]map[address]bool` |
| `roleAdmin` | `map[bytes32]bytes32` |
| `totalSupply` | `uint256` |
| `balances` | `map[address]uint256` |
| `allowances` | `map[address]map[address]uint256` |

| transition | access | guard |
|---|---|---|
| `grantRole` | `onlyRole(getRoleAdmin(role))` | `!hasRole(role, account)` |
| `revokeRole` | `onlyRole(getRoleAdmin(role))` | `hasRole(role, account)` |
| `renounceRole` |  | `callerConfirmation == caller && hasRole(role, callerConfirmation)` |
| `transfer` |  | `to != address(0) && balances[caller] >= value` |
| `approve` |  | `spender != address(0) && current == allowances[caller][spender]` |
| `transferFrom` |  | `allowances[from][caller] >= value && from != address(0) && to != address(0) && balances[from] >= value` |
| `mint` | `onlyRole(MINTER_ROLE)` | `to != address(0)` |
| `burn` |  | `balances[caller] >= value` |

## Invariants

| invariant | status |
|---|---|
| `sum(totalSupply) - sum(balances) == 0` | proved (`PflowOz.sum_balances_eq_totalSupply`) |

## Conformance

- 15 traces, 95 of 107 steps replayed on real OpenZeppelin; 5 seeded bugs, every one caught.
- Where OZ and the net differ: [docs/divergences/ERC20.md](divergences/ERC20.md).
