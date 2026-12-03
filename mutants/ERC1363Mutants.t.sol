// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {PflowERC1363} from "../src/PflowERC1363.sol";
import {ERC1363TracesTest} from "../test/generated/ERC1363Traces.t.sol";

contract C1MintOpen is PflowERC1363 {
    constructor(address a, address m) PflowERC1363(a, m) {}
    function mint(address to, uint256 v) public override { _mint(to, v); }
}
contract C2TransferFee is PflowERC1363 {
    constructor(address a, address m) PflowERC1363(a, m) {}
    // transferAndCall is not virtual in OZ, so the hooks cannot be skipped from outside; transferAndCall
    // calls the public transfer, which can be broken: a 1-unit fee
    function transfer(address to, uint256 v) public override(ERC20, IERC20) returns (bool) {
        bool ok = super.transfer(to, v);
        if (v > 0 && balanceOf(_msgSender()) > 0) _burn(_msgSender(), 1);
        return ok;
    }
}
contract C3ApproveDropsOne is PflowERC1363 {
    constructor(address a, address m) PflowERC1363(a, m) {}
    function approve(address s, uint256 v) public override(ERC20, IERC20) returns (bool) { return super.approve(s, v == 1 ? 0 : v); } // approveAndCall goes through approve
}
contract MutantC1 is ERC1363TracesTest { function _newDut(address a, address m) internal override returns (PflowERC1363) { return new C1MintOpen(a, m); } }
contract MutantC2 is ERC1363TracesTest { function _newDut(address a, address m) internal override returns (PflowERC1363) { return new C2TransferFee(a, m); } }
contract MutantC3 is ERC1363TracesTest { function _newDut(address a, address m) internal override returns (PflowERC1363) { return new C3ApproveDropsOne(a, m); } }
