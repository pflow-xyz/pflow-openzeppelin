// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {TimelockController} from "@openzeppelin/contracts/governance/TimelockController.sol";

/// Device under test for pflow/TimelockController: OpenZeppelin Contracts v5.1.0's TimelockController.
///
/// One deliberate difference, and only one: `hashOperation` returns the salt. The net takes the
/// operation id as a binding (a net cannot hash), so the test sets `salt = id` and the id the net
/// names is the id OZ stores. Everything else (the state machine, the order of checks, the errors,
/// the role gating, the self-administration) is OZ's code, unmodified. The id derivation itself,
/// keccak256(abi.encode(target, value, data, predecessor, salt)), is out of scope: it is a hash.
/// Consequence the docs record: the predecessor is not part of an operation's identity here.
contract PflowTimelock is TimelockController {
    constructor(uint256 minDelay, address proposer, address executor, address admin)
        TimelockController(minDelay, _one(proposer), _one(executor), admin)
    {}

    function _one(address a) private pure returns (address[] memory r) {
        r = new address[](1);
        r[0] = a;
    }

    function hashOperation(address, uint256, bytes calldata, bytes32, bytes32 salt)
        public
        pure
        override
        returns (bytes32)
    {
        return salt;
    }
}
