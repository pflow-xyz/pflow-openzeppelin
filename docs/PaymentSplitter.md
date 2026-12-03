# PaymentSplitter

*PaymentSplitter (OpenZeppelin v4.9.6): pull payments in fixed shares*

Upstream: OpenZeppelin Contracts `v4.9.6` (MIT): `PaymentSplitter.sol`.

Net: `nets/PaymentSplitter.json`, adapter contract `src/PflowPaymentSplitter.sol`, replayed by `test/generated/PaymentSplitterTraces.t.sol`.

**This one is a v4.9.6 formalization.** OpenZeppelin removed `PaymentSplitter` in v5.0, and v5 has no successor in
`finance/` (it holds `VestingWallet` and `VestingWalletCliff` only; the release notes point at `VestingWallet` and
at pull-payment patterns). The contract is stateful (shares, what each payee was already paid) and widely forked, so it
is modelled from the last tag that has it, v4.9.6, as a second pinned submodule (`lib/openzeppelin-contracts-4.9`,
remapped `oz49/`). Nothing else in this repository uses v4.9.6.

**What the net models.** Two payees with fixed shares (the constructor is the only way to add one, so shares never
change after deployment). `release(account)` pays the account its pending share of everything the splitter has received:
`(walletBalance + totalReleased) * shares[account] / totalShares - released[account]`. `fund` is the transfer into the
splitter. OZ reverts with `require` strings, modelled as net errors whose signature is `Error(string)` and compared
byte for byte (`PaymentSplitter: account has no shares`, `PaymentSplitter: account is not due payment`), in OZ's order.

**What it leaves out.** ETH release (the same arithmetic over the ETH balance), more than one token at once, and a
variable number of payees (two is enough to exercise the integer division and the already-released term).

**Invariants (derived, checked after every replayed step on real OZ).** `sum(shares) == totalShares` (as a count of
entries), and the token ledger: `walletBalance + totalReleased == totalFunded`, `walletBalance + sum(released) ==
totalFunded` and `walletBalance + sum(balances) == totalFunded`.

**Findings.** None in the contract. Worth knowing, because the net makes it visible: rounding goes to the splitter, not
to a payee. With shares 1 and 3 and 7 received, the payees can draw 1 and 5, and 1 stays in the splitter until more
arrives (the probe `rounding` replays this).

## Places and transitions

| place | type |
|---|---|
| `payee1` | `address` |
| `payee2` | `address` |
| `shares` | `map[address]uint256` |
| `totalShares` | `uint256` |
| `walletBalance` | `uint256` |
| `totalFunded` | `uint256` |
| `totalReleased` | `uint256` |
| `released` | `map[address]uint256` |
| `balances` | `map[address]uint256` |

| transition | access | guard |
|---|---|---|
| `fund` |  | `amount >= 0` |
| `release` |  | `payment == (walletBalance + totalReleased) * shares[account] / totalShares - released[account] && shares[account] > 0 && payment != 0` |

## Invariants

| invariant | status |
|---|---|
| `sum(shares) == 4` | checked (every explored state, every replayed step on real OZ) |
| `sum(walletBalance) - sum(totalFunded) + sum(balances) == 0` | checked (every explored state, every replayed step on real OZ) |
| `sum(walletBalance) - sum(totalFunded) + sum(released) == 0` | checked (every explored state, every replayed step on real OZ) |
| `sum(walletBalance) - sum(totalFunded) + sum(totalReleased) == 0` | checked (every explored state, every replayed step on real OZ) |

## Conformance

- 18 traces, 110 of 110 steps replayed on real OpenZeppelin; 7 seeded bugs, every one caught.
- Where OZ and the net differ: [docs/divergences/PaymentSplitter.md](divergences/PaymentSplitter.md).
