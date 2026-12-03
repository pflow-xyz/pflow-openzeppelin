// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";

/// Device under test for pflow/AccessControl: OpenZeppelin Contracts v5.1.0's AccessControl,
/// unmodified; the constructor grants DEFAULT_ADMIN_ROLE as the OZ wizard does.
contract PflowAccessControl is AccessControl {
    constructor(address admin) {
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
    }
}
