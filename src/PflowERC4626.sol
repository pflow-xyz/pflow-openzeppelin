// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {ERC4626} from "@openzeppelin/contracts/token/ERC20/extensions/ERC4626.sol";
import {Ownable} from "@openzeppelin/contracts/access/Ownable.sol";

/// The underlying asset of the vault. The net models it as three places the vault's transitions
/// touch (assetBalances, assetSupply, totalAssets) and lets the owner create assets from nothing
/// (fundAssets, harvest). This mock is exactly that: an OZ ERC20 whose supply the vault's owner
/// controls. The net has no asset-allowance place, so the vault is an unlimited spender: the
/// one place the asset is not stock OZ (docs/ERC4626.md, "modelling assumptions").
contract PflowAsset is ERC20 {
    address public immutable vault;

    constructor() ERC20("Pflow Asset", "PFA") {
        vault = msg.sender;
    }

    function mint(address to, uint256 amount) external {
        require(msg.sender == vault, "vault only");
        _mint(to, amount);
    }

    function _spendAllowance(address owner, address spender, uint256 value) internal override {
        if (spender == vault) return;
        super._spendAllowance(owner, spender, value);
    }
}

/// Device under test for pflow/ERC4626: OpenZeppelin Contracts v5.1.0's ERC4626 (default
/// decimals offset 0, the virtual-share rounding the net writes down) + Ownable. `fundAssets` and
/// `harvest` are the net's two owner-gated asset transitions; the probes read the asset.
contract PflowERC4626 is ERC4626, Ownable {
    constructor(address initialOwner)
        ERC4626(new PflowAsset())
        ERC20("Pflow Vault", "pVLT")
        Ownable(initialOwner)
    {}

    /// net: fundAssets(to, assets), onlyOwner: assets appear at `to`.
    function fundAssets(address to, uint256 assets) external virtual onlyOwner {
        PflowAsset(asset()).mint(to, assets);
    }

    /// net: harvest(assets), onlyOwner: yield arrives at the vault (totalAssets and assetSupply grow).
    function harvest(uint256 assets) external virtual onlyOwner {
        PflowAsset(asset()).mint(address(this), assets);
    }

    /// net: assetBalances[a]
    function assetBalanceOf(address a) external view returns (uint256) {
        return IERC20(asset()).balanceOf(a);
    }

    /// net: assetSupply
    function assetSupply() external view returns (uint256) {
        return IERC20(asset()).totalSupply();
    }
}
