// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";
import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";
import {PflowAccessControl} from "../src/PflowAccessControl.sol";
import {AccessControlTracesTest} from "../test/generated/AccessControlTraces.t.sol";

contract AM1GrantOpen is PflowAccessControl {
    constructor(address a) PflowAccessControl(a) {}
    function grantRole(bytes32 role, address account) public override { _grantRole(role, account); } // no admin check
}
contract AM2RenounceNoConfirm is PflowAccessControl {
    constructor(address a) PflowAccessControl(a) {}
    function renounceRole(bytes32 role, address) public override { _revokeRole(role, _msgSender()); } // ignores the confirmation
}
contract AM3RevokeByAnyAdminRole is PflowAccessControl {
    constructor(address a) PflowAccessControl(a) {}
    function revokeRole(bytes32 role, address account) public override { require(hasRole(DEFAULT_ADMIN_ROLE, _msgSender()) || hasRole(role, _msgSender()), "x"); _revokeRole(role, account); }
}
contract MutantAC1 is AccessControlTracesTest { function _newDut(address a) internal override returns (PflowAccessControl) { return new AM1GrantOpen(a); } }
contract MutantAC2 is AccessControlTracesTest { function _newDut(address a) internal override returns (PflowAccessControl) { return new AM2RenounceNoConfirm(a); } }
contract MutantAC3 is AccessControlTracesTest { function _newDut(address a) internal override returns (PflowAccessControl) { return new AM3RevokeByAnyAdminRole(a); } }

// AM4 (grantRole also grants DEFAULT_ADMIN_ROLE) is only in the Enumerable suite: the plain AccessControl
// traces use the single DEFAULT_ADMIN_ROLE, where that mutant is equivalent. Recorded in docs/divergences/AccessControl.md.
