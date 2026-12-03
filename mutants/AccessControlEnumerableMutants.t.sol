// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";
import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";
import {PflowAccessControlEnumerable} from "../src/PflowAccessControlEnumerable.sol";
import {AccessControlEnumerableTracesTest} from "../test/generated/AccessControlEnumerableTraces.t.sol";

contract AEM1GrantOpen is PflowAccessControlEnumerable {
    constructor(address a) PflowAccessControlEnumerable(a) {}
    function grantRole(bytes32 role, address account) public override(AccessControl, IAccessControl) { _grantRole(role, account); } // no admin check
}
contract AEM2RenounceNoConfirm is PflowAccessControlEnumerable {
    constructor(address a) PflowAccessControlEnumerable(a) {}
    function renounceRole(bytes32 role, address) public override(AccessControl, IAccessControl) { _revokeRole(role, _msgSender()); } // ignores the confirmation
}
contract AEM3RevokeByAnyAdminRole is PflowAccessControlEnumerable {
    constructor(address a) PflowAccessControlEnumerable(a) {}
    function revokeRole(bytes32 role, address account) public override(AccessControl, IAccessControl) { require(hasRole(DEFAULT_ADMIN_ROLE, _msgSender()) || hasRole(role, _msgSender()), "x"); _revokeRole(role, account); }
}
contract AEM4GrantAlsoAdmin is PflowAccessControlEnumerable {
    constructor(address a) PflowAccessControlEnumerable(a) {}
    function grantRole(bytes32 role, address account) public override(AccessControl, IAccessControl) onlyRole(getRoleAdmin(role)) { _grantRole(role, account); _grantRole(DEFAULT_ADMIN_ROLE, account); }
}
contract MutantAE1 is AccessControlEnumerableTracesTest { function _newDut(address a) internal override returns (PflowAccessControlEnumerable) { return new AEM1GrantOpen(a); } }
contract MutantAE2 is AccessControlEnumerableTracesTest { function _newDut(address a) internal override returns (PflowAccessControlEnumerable) { return new AEM2RenounceNoConfirm(a); } }
contract MutantAE3 is AccessControlEnumerableTracesTest { function _newDut(address a) internal override returns (PflowAccessControlEnumerable) { return new AEM3RevokeByAnyAdminRole(a); } }
contract MutantAE4 is AccessControlEnumerableTracesTest { function _newDut(address a) internal override returns (PflowAccessControlEnumerable) { return new AEM4GrantAlsoAdmin(a); } }
