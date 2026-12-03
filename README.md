# pflow-openzeppelin

**pflow nets as the executable spec for OpenZeppelin's stateful contracts, replayed against the real OpenZeppelin Solidity.**
The first illustrative project for pflow as an autoformalizer: a contract becomes a Petri net; the net becomes bounded
reachability traces and derived P-invariants; Foundry replays every trace on the *unmodified* OpenZeppelin contract and
checks the invariants after every step; where the net and OpenZeppelin disagree, the disagreement is recorded, not hidden;
where an invariant is simple enough, a Lean theorem proves it.

Upstream: [OpenZeppelin Contracts](https://github.com/OpenZeppelin/openzeppelin-contracts) **v5.1.0**
(commit `69c8def5f222ff96f2b5beff05dfba996368aa79`, MIT), pinned as a git submodule, plus **v4.9.6** for PaymentSplitter alone
(removed in v5.0; see [docs/PaymentSplitter.md](docs/PaymentSplitter.md)). This repository tests OpenZeppelin and copies none of it
(`NOTICE`). Code and docs here: MIT.

## What is covered, and how deep

| contract | traces replayed on real OZ | seeded bugs caught | invariants |
|---|---|---|---|
| [ERC20](docs/ERC20.md) | 15 | 5/5 | `sum(totalSupply) = sum(balances)`: **proved** |
| [Ownable](docs/Ownable.md), [AccessControl](docs/AccessControl.md), [AccessControlEnumerable](docs/AccessControlEnumerable.md) | 4, 6, 8 | 3, 3, 4 | none derived (role/owner sets are symbolic) |
| [ERC721](docs/ERC721.md) | 11 | 4/4 | `count(owners) = sum(balances)`: checked |
| [ERC1155](docs/ERC1155.md) | 12 | 4/4 | `sum(balances) = sum(tokenSupply)`: checked |
| [ERC4626](docs/ERC4626.md) | 9 (+ fuzzed share/asset equations) | 4/4 | two ledger invariants: checked |
| [ERC2612](docs/ERC2612.md) (permit), [ERC1363](docs/ERC1363.md) | 16, 15 | 3/3, 3/3 | `sum(totalSupply) = sum(balances)`: **proved** |
| [TimelockController](docs/TimelockController.md) | 69 | 8/8 | none derived; lifecycle safety checked by traces |
| [VestingWallet](docs/VestingWallet.md) (+ Cliff) | 31 | 7/7 | two conservation laws: checked |
| [PaymentSplitter](docs/PaymentSplitter.md) (v4.9.6) | 18 | 7/7 | four ledger invariants: checked |
| [Governor](docs/Governor.md) (subset: propose, vote, cancel, execute) | 72 | 9/9 | none derived; state machine checked by traces |

[docs/README.md](docs/README.md) has the generated table (exact step counts). Each contract page lists its places, transitions,
guards, what is modelled and left out, and its divergences.

**Proved vs checked.** *Proved* means a Lean 4 theorem (core Lean, no Mathlib, no `sorry`; axioms are `propext` and `Quot.sound`
only): [lean/](lean/README.md). That is one invariant, for the three ERC-20 nets. *Checked* means it held in every state of the
bounded reachability graph the traces were cut from and after every replayed step on real OpenZeppelin, and the suite is
mutation-tested: every seeded bug in a patched copy of OpenZeppelin is caught by a replayed trace (and a control, the unmodified
code through the same path, must pass: without it a harness fault would look like a kill). Checked is not proved, and
`proofs/status.json` says which is which for every invariant. The Lean model is a hand-written transcription of the net's
effect, tied to the nets by `tools/check_lean_model.py` (it fails if the net's arcs change), not Lean generated from the net:
the planned `pflow_lean` generator refuses data places and guards, which every net here has.

## Where OpenZeppelin and the net differ

Full lists: [docs/divergences/](docs/divergences/). Each is a *ruled divergence*: the generated test asserts OpenZeppelin's actual
behaviour (the revert data, byte for byte) and the divergence's id and count are published, so a divergence cannot grow silently.
The classes:

- **Silent no-ops in access control** (`noop-grant`, `noop-revoke`, `noop-renounce`). `grantRole` of a held role, `revokeRole`
  of a missing one, `renounceRole` of a role not held all *succeed* in OpenZeppelin and change nothing (so they emit events for
  nothing); the net refuses them. This is OpenZeppelin's documented behaviour, but it is a place where "the event log is the
  state" is false.
- **Values the contract derives, the net checks** (`stale-derived-binding`, `stale-read-binding`). A net cannot compute a
  share price, a vesting amount or a timestamp sum; it takes the value as a binding and its guard checks it equals what the
  formula gives. A wrong claim is refused by the net; OpenZeppelin's functions take no such argument. Not a bug, a consequence of
  modelling by guards.
- **int64** (`int64-bound`, `int64-guard-arithmetic`). The net's integers stop at int64; OpenZeppelin's are `uint256`. Traces
  end where the two leave the common region.
- **Real contract findings**:
  - `VestingWallet`: after `renounceOwnership`, `release` reverts (`ERC20InvalidReceiver`) and every vested token is stuck, because
    `owner()` is `address(0)` (`release-to-zero-owner`). The net, which has no such check, would credit the zero address.
  - `ERC4626`: the order of checks differs when `deposit`/`mint` has a zero receiver *and* the caller cannot pay: OpenZeppelin
    attempts the asset transfer first (`asset-transfer-before-receiver-check`), so the error a caller sees depends on their
    balance. A zero-amount `withdraw`/`redeem` from a zero-address share owner is a no-op in the net (it has no clause against
    it) and reverts `ERC20InvalidApprover(0)` in OpenZeppelin, because `_spendAllowance` writes the allowance back
    (`zero-address-share-owner`): the net is weaker than the contract there.
  - `ERC2612`: a malformed signature makes `ECDSA.recover` revert `ECDSAInvalidSignature` before signer and owner are
    compared; the net's ecrecover gives `address(0)` and names `ERC2612InvalidSigner`. Both refuse (`malformed-signature`).
  - `ERC1155`: a short batch reverts `ERC1155InsufficientBalance` from inside OpenZeppelin's loop, naming the element; the
    net's guard grammar has no per-element clause, so it refuses with an underflow. Both refuse (`batch-balance-error`).
  - `PaymentSplitter`: rounding goes to the splitter, never to a payee (documented, replayed).

## What is left out, and why

Skipped on purpose (pure functions of their inputs, so there is no state to formalize; a net adds nothing a unit test does not):
`Math`, `SafeCast`, `SignedMath`, `Strings`, `Bytes`, `Arrays`; `ECDSA`, `MessageHashUtils`, `SignatureChecker`, `EIP712`
(hashing and recovery: the net takes a signer as a binding, `ERC2612` shows how); `Proxy`, `ERC1967`, `Clones`, `UUPS`,
`BeaconProxy`, `Initializable` plumbing (delegatecall and storage-slot mechanics, not token or access state).
Modelled only in part, and documented on each contract's page: Timelock batches, executed payloads and ETH; Governor's queue /
timelock extensions, vote power, fractional quorum, signatures and multi-action proposals; VestingWallet and PaymentSplitter ETH
release and multiple tokens; ERC-1155 and ERC-721 receiver hooks are modelled, URI and metadata are not. Events are not
compared (the nets declare them, the replay does not yet assert them).

## Run it

```bash
git clone --recurse-submodules https://github.com/pflow-xyz/pflow-openzeppelin && cd pflow-openzeppelin
make test        # forge test: every generated trace on real OpenZeppelin, invariants after every step
make mutants     # tools/mutants.sh: each seeded bug must be caught, each control must pass
make check-gen   # generated tests, docs, mutants and graph are what the generators produce
make lean        # model matches the nets, the proofs build, no sorry
make check-explore   # the nets and traces pflow-rs does not ship are what tools/nets and tools/explore produce
```

Needs [Foundry](https://getfoundry.sh), Python 3, Lean 4 (via `elan`) and, for `check-explore`, a Rust toolchain.

## How it is built

- `nets/` the nets (pflow-rs token-model schemas). The canonical ones (ERC20, 721, 1155, 4626, 2612, 1363, Ownable, AccessControl)
  are sliced from [pflow-rs](https://github.com/pflow-xyz/pflow-rs) by `tools/import_pflow.py` and pinned in `pflow-rs.lock`;
  model bugs are fixed there and pushed upstream, not forked. The four others (Timelock, VestingWallet, PaymentSplitter, Governor)
  are authored in `tools/nets/*.py` and explored by `tools/explore` (a small Rust program over pflow-rs's `bounded` and
  `invariants` crates, extended with `prefixes` and `probes` so traces reach states a beam search does not).
- `conformance/` the traces: bounded reachability with the net's own verdict per step (valid, or which guard failed and which
  custom error it names), plus derived P-invariants (conformance v6, pflow-rs `docs/conformance-v6.md`).
- `adapters/` + `src/Pflow*.sol` the glue between a net's bindings and OpenZeppelin's ABI, and the ruled divergences.
  `tools/gen_trace_tests.py` generates `test/generated/*Traces.t.sol` from net + conformance + adapter.
- `mutants/` patched copies of the pinned source with one seeded bug each, `tools/mk_*_mutants.py`.
- `lean/` the proofs. `graph/openzeppelin.jsonld` the nets as nodes and edges (contract, net, place, transition, invariant,
  divergence, upstream source) for the pflow ontology, generated by `tools/export_graph.py`.

CI is GitHub Actions with Foundry and Lean, not Bazel. Bazel fits repositories that build Go and generate Solidity from it
(bitwrap-io); this one has no Go build to orchestrate, and Foundry's dependency model is submodules, so a Bazel wrapper would
add a layer and no check.

## Status

Not audited, not a replacement for audits. Findings above are properties of OpenZeppelin v5.1.0 (v4.9.6 for the splitter) as
replayed here. The Lean step covers one invariant; the rest are tracked in `proofs/status.json` as *checked*.
Open: Lean for the other invariants (needs the net-to-Lean generator to accept data places and guards), a `GovernorTimelockControl`
net composed with the TimelockController net, and a PR adding the graph to the ontology repository.
