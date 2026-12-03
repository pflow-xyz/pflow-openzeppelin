// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

// A suite that has never failed has shown nothing. Each mutant below is
// PflowERC20 (OpenZeppelin's ERC20 + ERC20Burnable + AccessControl) with one
// deliberate bug; the generated conformance traces are replayed against it and
// every one of them MUST be caught (tools/mutants.sh requires the suite to
// fail for each contract in this file).

import {PflowERC20} from "../../src/PflowERC20.sol";
import {ERC20TracesTest} from "../generated/ERC20Traces.t.sol";

contract M1TransferFee is PflowERC20 {
    constructor(address a, address m) PflowERC20(a, m) {}
    // a hidden 1-unit fee on every transfer: supply and balances still agree
    function _update(address from, address to, uint256 value) internal override {
        super._update(from, to, value);
        if (from != address(0) && to != address(0) && value > 0 && balanceOf(from) > 0) super._update(from, address(0), 1);
    }
}

contract M2MintOpen is PflowERC20 {
    constructor(address a, address m) PflowERC20(a, m) {}
    // forgot onlyRole(MINTER_ROLE)
    function mint(address to, uint256 amount) public override { _mint(to, amount); }
}

contract M3BurnExtra is PflowERC20 {
    constructor(address a, address m) PflowERC20(a, m) {}
    function burn(uint256 value) public override {
        super.burn(value);
        if (value > 0 && balanceOf(_msgSender()) > 0) _burn(_msgSender(), 1);
    }
}

contract M4ApproveDropsOne is PflowERC20 {
    constructor(address a, address m) PflowERC20(a, m) {}
    function approve(address spender, uint256 value) public override returns (bool) {
        return super.approve(spender, value == 1 ? 0 : value);
    }
}

contract M5MintWrongReceiver is PflowERC20 {
    constructor(address a, address m) PflowERC20(a, m) {}
    // mints to the caller instead of `to` when amount is 1
    function mint(address to, uint256 amount) public override onlyRole(MINTER_ROLE) { _mint(amount == 1 ? msg.sender : to, amount); }
}

abstract contract Mutated is ERC20TracesTest {}
contract MutantM1 is ERC20TracesTest { function _newToken(address a, address m) internal override returns (PflowERC20) { return new M1TransferFee(a, m); } }
contract MutantM2 is ERC20TracesTest { function _newToken(address a, address m) internal override returns (PflowERC20) { return new M2MintOpen(a, m); } }
contract MutantM3 is ERC20TracesTest { function _newToken(address a, address m) internal override returns (PflowERC20) { return new M3BurnExtra(a, m); } }
contract MutantM4 is ERC20TracesTest { function _newToken(address a, address m) internal override returns (PflowERC20) { return new M4ApproveDropsOne(a, m); } }
contract MutantM5 is ERC20TracesTest { function _newToken(address a, address m) internal override returns (PflowERC20) { return new M5MintWrongReceiver(a, m); } }
