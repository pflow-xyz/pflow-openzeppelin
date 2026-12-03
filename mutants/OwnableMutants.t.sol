// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
import {PflowOwnable} from "../src/PflowOwnable.sol";
import {OwnableTracesTest} from "../test/generated/OwnableTraces.t.sol";

contract OM1ZeroOwner is PflowOwnable {
    constructor(address o) PflowOwnable(o) {}
    function transferOwnership(address n) public override onlyOwner { _transferOwnership(n); } // no zero check
}
contract OM2RenounceNoop is PflowOwnable {
    constructor(address o) PflowOwnable(o) {}
    function renounceOwnership() public override onlyOwner {}
}
contract OM3TransferOpen is PflowOwnable {
    constructor(address o) PflowOwnable(o) {}
    function transferOwnership(address n) public override { require(n != address(0), "z"); _transferOwnership(n); } // no onlyOwner
}
contract MutantO1 is OwnableTracesTest { function _newDut(address a) internal override returns (PflowOwnable) { return new OM1ZeroOwner(a); } }
contract MutantO2 is OwnableTracesTest { function _newDut(address a) internal override returns (PflowOwnable) { return new OM2RenounceNoop(a); } }
contract MutantO3 is OwnableTracesTest { function _newDut(address a) internal override returns (PflowOwnable) { return new OM3TransferOpen(a); } }
