// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {Ownable} from "@openzeppelin/contracts/access/Ownable.sol";

/// Device under test for pflow/Ownable: OpenZeppelin Contracts v5.1.0's Ownable, unmodified.
contract PflowOwnable is Ownable {
    constructor(address initialOwner) Ownable(initialOwner) {}
}
