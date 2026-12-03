// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {VestingWallet} from "@openzeppelin/contracts/finance/VestingWallet.sol";
import {VestingWalletCliff} from "@openzeppelin/contracts/finance/VestingWalletCliff.sol";

/// The token the wallet vests. Anyone can fund the wallet: `mint` here is the test's funding transfer.
contract PflowVestingToken is ERC20 {
    constructor() ERC20("Vested", "VST") {}

    function mint(address to, uint256 amount) external {
        _mint(to, amount);
    }
}

/// Device under test for pflow/VestingWallet: OpenZeppelin Contracts v5.1.0's VestingWalletCliff (which is
/// VestingWallet plus a cliff), unmodified. Ours: the constructor deploys the token, `fund` pays the wallet
/// in it, `releaseToken` is OZ's release(address token) for that token, and the probes read the net's places.
contract PflowVestingWallet is VestingWalletCliff {
    PflowVestingToken public immutable token;

    /// `cliffTimestamp` is the absolute cliff the net holds (start + cliffSeconds).
    constructor(address beneficiary, uint64 startTimestamp, uint64 durationSeconds, uint64 cliffTimestamp)
        VestingWallet(beneficiary, startTimestamp, durationSeconds)
        VestingWalletCliff(cliffTimestamp - startTimestamp)
    {
        token = new PflowVestingToken();
    }

    function fund(uint256 amount) external {
        token.mint(address(this), amount);
    }

    function releaseToken() external {
        release(address(token));
    }

    function walletBalanceOf() external view returns (uint256) {
        return token.balanceOf(address(this));
    }

    function releasedToken() external view returns (uint256) {
        return released(address(token));
    }

    function fundedTotal() external view returns (uint256) {
        return token.totalSupply();
    }

    function tokenBalanceOf(address a) external view returns (uint256) {
        return token.balanceOf(a);
    }
}
