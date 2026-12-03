// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

// The net's share-price equations, as a stateful fuzz against real OpenZeppelin ERC4626.
//
// Why this exists: the v6 traces reach almost no state with a share price other than 1 (the
// beam keeps states by how many places are in use, and the vault's price only moves after a
// `harvest` with shares outstanding). A mutant that rounds deposits up survives all nine
// traces (mutants/ERC4626Mutants.t.sol, V1). The net does state the rounding: it is the guard
// of each transition, copied here verbatim from nets/ERC4626.json:
//
//   deposit : shares == assets * (totalSupply + 1) / (totalAssets + 1)
//   mint    : assets == (shares * (totalAssets + 1) + totalSupply) / (totalSupply + 1)
//   withdraw: shares == (assets * (totalSupply + 1) + totalAssets) / (totalAssets + 1)
//   redeem  : assets == shares * (totalAssets + 1) / (totalSupply + 1)
//
// and its arcs: each firing moves exactly those quantities (see _check). The invariants are the
// two P-invariants derived in conformance/ERC4626.json.

import {Test} from "forge-std/Test.sol";
import {PflowERC4626} from "../src/PflowERC4626.sol";

contract ERC4626EquationsTest is Test {
    PflowERC4626 internal v;
    address internal constant OWNER = address(uint160(0xa1));
    address[3] internal who = [address(uint160(0xb0)), address(uint160(0xc3)), address(uint160(0xa2))];

    function _newDut(address owner_) internal virtual returns (PflowERC4626) {
        return new PflowERC4626(owner_);
    }

    function setUp() public {
        v = _newDut(OWNER);
    }

    function _invariants() internal view {
        int256 assets;
        uint256 sh;
        for (uint256 i = 0; i < 3; i++) {
            assets += int256(v.assetBalanceOf(who[i]));
            sh += v.balanceOf(who[i]);
        }
        assets += int256(v.assetBalanceOf(OWNER));
        // sum(assetBalances) - assetSupply + totalAssets == 0 (the vault's own balance is totalAssets)
        assertEq(assets - int256(v.assetSupply()) + int256(v.totalAssets()), 0, "asset conservation");
        // sum(totalSupply) - sum(balances) == 0
        assertEq(int256(v.totalSupply()) - int256(sh), 0, "share conservation");
    }

    struct Pre { uint256 ts; uint256 ta; uint256 bal; uint256 abal; }

    function _pre(address a) internal view returns (Pre memory p) {
        p = Pre(v.totalSupply(), v.totalAssets(), v.balanceOf(a), v.assetBalanceOf(a));
    }

    function testFuzz_netEquations(uint8[24] calldata ops, uint32[24] calldata amts) public {
        for (uint256 i = 0; i < 24; i++) {
            address a = who[ops[i] % 3];
            address b = who[(ops[i] / 3) % 3];
            uint256 amt = amts[i] % 5000;
            uint256 op = (ops[i] / 9) % 6;
            Pre memory p = _pre(a);
            if (op == 0) {
                vm.prank(OWNER); v.fundAssets(a, amt);
            } else if (op == 1) {
                vm.prank(OWNER); v.harvest(amt % 700);
            } else if (op == 2) { // deposit
                uint256 assets = amt > p.abal ? p.abal : amt;
                uint256 want = assets * (p.ts + 1) / (p.ta + 1);
                vm.prank(a); uint256 got = v.deposit(assets, b);
                assertEq(got, want, "deposit shares == assets*(ts+1)/(ta+1)");
                assertEq(v.totalSupply(), p.ts + want); assertEq(v.totalAssets(), p.ta + assets);
                assertEq(v.assetBalanceOf(a), p.abal - assets);
            } else if (op == 3) { // mint
                uint256 shares = amt;
                uint256 want = (shares * (p.ta + 1) + p.ts) / (p.ts + 1);
                if (want > p.abal) continue;
                vm.prank(a); uint256 got = v.mint(shares, b);
                assertEq(got, want, "mint assets == (shares*(ta+1)+ts)/(ts+1)");
                assertEq(v.totalSupply(), p.ts + shares); assertEq(v.totalAssets(), p.ta + want);
            } else if (op == 4) { // withdraw (owner = caller, so no allowance is spent)
                uint256 max = v.maxWithdraw(a);
                uint256 assets = amt > max ? max : amt;
                uint256 want = (assets * (p.ts + 1) + p.ta) / (p.ta + 1);
                vm.prank(a); uint256 got = v.withdraw(assets, b, a);
                assertEq(got, want, "withdraw shares == (assets*(ts+1)+ta)/(ta+1)");
                assertEq(v.totalSupply(), p.ts - want); assertEq(v.totalAssets(), p.ta - assets);
                assertEq(v.balanceOf(a), p.bal - want);
            } else { // redeem
                uint256 shares = amt > p.bal ? p.bal : amt;
                uint256 want = shares * (p.ta + 1) / (p.ts + 1);
                vm.prank(a); uint256 got = v.redeem(shares, b, a);
                assertEq(got, want, "redeem assets == shares*(ta+1)/(ts+1)");
                assertEq(v.totalSupply(), p.ts - shares); assertEq(v.totalAssets(), p.ta - want);
            }
            _invariants();
        }
    }
}
