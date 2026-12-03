// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
import {PflowERC4626, PflowAsset} from "../src/PflowERC4626.sol";
import {ERC4626TracesTest} from "../test/generated/ERC4626Traces.t.sol";
import {ERC4626EquationsTest} from "../test/ERC4626Equations.t.sol";
import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";

contract V1RoundUp is PflowERC4626 {
    constructor(address o) PflowERC4626(o) {}
    // shares round up on deposit (the vault gives away value)
    function _convertToShares(uint256 assets, Math.Rounding) internal view override returns (uint256) {
        return Math.mulDiv(assets, totalSupply() + 1, totalAssets() + 1, Math.Rounding.Ceil);
    }
}
contract V2FundOpen is PflowERC4626 {
    constructor(address o) PflowERC4626(o) {}
    function fundAssets(address to, uint256 a) external override { PflowAsset(asset()).mint(to, a); } // no onlyOwner
}
contract V3WithdrawSkipsAllowance is PflowERC4626 {
    constructor(address o) PflowERC4626(o) {}
    function _withdraw(address caller, address receiver, address owner, uint256 assets, uint256 shares) internal override {
        _burn(owner, shares); // no _spendAllowance
        SafeERC20.safeTransfer(IERC20(asset()), receiver, assets);
        emit Withdraw(caller, receiver, owner, assets, shares);
    }
}
contract V4HarvestSkim is PflowERC4626 {
    constructor(address o) PflowERC4626(o) {}
    function harvest(uint256 a) external override onlyOwner { PflowAsset(asset()).mint(address(this), a); if (a > 1) PflowAsset(asset()).mint(owner(), 1); }
}
// V1 survives every v6 trace (they never reach a share price other than 1); the net-equation fuzz kills it.
contract MutantV1 is ERC4626EquationsTest { function _newDut(address o) internal override returns (PflowERC4626) { return new V1RoundUp(o); } }
contract MutantV2 is ERC4626TracesTest { function _newDut(address o) internal override returns (PflowERC4626) { return new V2FundOpen(o); } }
contract MutantV3 is ERC4626TracesTest { function _newDut(address o) internal override returns (PflowERC4626) { return new V3WithdrawSkipsAllowance(o); } }
contract MutantV4 is ERC4626TracesTest { function _newDut(address o) internal override returns (PflowERC4626) { return new V4HarvestSkim(o); } }
