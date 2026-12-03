# VestingWallet

*VestingWallet (+Cliff): linear token vesting to a beneficiary*

Upstream: OpenZeppelin Contracts `v5.1.0` (MIT): `Ownable.sol`, `VestingWallet.sol`, `VestingWalletCliff.sol`.

Net: `nets/VestingWallet.json`, adapter contract `src/PflowVestingWallet.sol`, replayed by `test/generated/VestingWalletTraces.t.sol`.

**What the net models.** OZ's `VestingWalletCliff` (which is `VestingWallet` plus a cliff) vesting one ERC-20.
`walletBalance` is the tokens the wallet holds, `released` what it has paid out, `totalFunded` the total ever sent to
it and `balances` what accounts hold. `fund` is the test's transfer into the wallet; `release` pays the beneficiary the
amount OZ's schedule makes releasable: nothing before the cliff, `total * (now - start) / duration - released` between
the cliff and the end, everything left from the end, where `total = walletBalance + released`. Ownership
(`transferOwnership`, `renounceOwnership`) is the canonical Ownable net, composed in: the owner is the beneficiary and
`release` pays whoever owns the wallet *now*. Time is the clock binding `now`.

**Modelling assumptions.** `release` carries the amount and the recipient as bindings that the guard pins (the net
cannot compute, it checks); OZ's `release(token)` takes neither. Schedule: start 10, duration 8, cliff 12.

**What it leaves out.** ETH release (the same arithmetic over the wallet's ETH balance), more than one token, and the
`vestedAmount` / `releasable` views as separate transitions (they are the formula in `release`'s guard).

**Invariants (derived, checked after every replayed step on real OZ).**
`released == sum(balances)` and `walletBalance + released == totalFunded`: tokens are conserved between the wallet,
the amount released and what the owners hold.

**Findings.**
- *Release after `renounceOwnership` reverts in OZ, and the tokens stay locked.* After renouncing, `owner()` is
  `address(0)`; OZ's `release` then tries `safeTransfer(token, address(0), amount)` and the ERC-20 refuses
  (`ERC20InvalidReceiver`). The net credits `balances[address(0)]`. Recorded as `release-to-zero-owner`. Not a bug in OZ
  (the alternative would be burning vested tokens), but a consequence of exposing `renounceOwnership` on a wallet that
  holds funds: the unvested and vested balance become unreachable until the end of time.
- *The clock must not run backwards.* The clock is a free binding in the net, so a step can come at a time earlier
  than a previous release; OZ then panics (`vested - released` underflows). On a real chain `block.timestamp` is monotone.
  Recorded as `clock-went-backwards`, with the Panic(0x11) asserted.

## Places and transitions

| place | type |
|---|---|
| `owner` | `address` |
| `walletBalance` | `uint256` |
| `released` | `uint256` |
| `totalFunded` | `uint256` |
| `balances` | `map[address]uint256` |
| `start` | `uint256` |
| `duration` | `uint256` |
| `cliff` | `uint256` |

| transition | access | guard |
|---|---|---|
| `fund` |  | `amount >= 0` |
| `release` |  | `to == owner && ((now < cliff && amount == 0) \|\| (now >= start + duration && amount == walletBalance) \|\| (now >= cliff && now < start + duration && amount == (walletBalance + released) * (now - start) / duration - released))` |
| `transferOwnership` | `onlyOwner` | `newOwner != address(0)` |
| `renounceOwnership` | `onlyOwner` |  |

## Invariants

| invariant | status |
|---|---|
| `sum(released) - sum(balances) == 0` | checked (every explored state, every replayed step on real OZ) |
| `sum(walletBalance) + sum(released) - sum(totalFunded) == 0` | checked (every explored state, every replayed step on real OZ) |

## Conformance

- 31 traces, 166 of 175 steps replayed on real OpenZeppelin; 7 seeded bugs, every one caught.
- Where OZ and the net differ: [docs/divergences/VestingWallet.md](divergences/VestingWallet.md).
