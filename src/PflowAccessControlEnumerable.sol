// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {AccessControlEnumerable} from "@openzeppelin/contracts/access/extensions/AccessControlEnumerable.sol";

/// Device under test for pflow/AccessControlEnumerable: OpenZeppelin Contracts v5.1.0's
/// AccessControlEnumerable, unmodified. The two probes only re-express OZ's public views in
/// the net's coordinates: the net numbers an EnumerableSet's slots from 1 (0 = absent), OZ's
/// getRoleMember(role, i) from 0.
contract PflowAccessControlEnumerable is AccessControlEnumerable {
    constructor(address admin) {
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
    }

    /// net: roleMembers[role][slot], slot 1-based, 0 when the slot is empty
    function slotMember(bytes32 role, uint256 slot) external view returns (address) {
        if (slot == 0 || slot > getRoleMemberCount(role)) return address(0);
        return getRoleMember(role, slot - 1);
    }

    /// net: roleMemberPositions[role][account] (the member's 1-based slot, 0 when absent)
    function memberSlot(bytes32 role, address account) external view returns (uint256) {
        address[] memory ms = getRoleMembers(role);
        for (uint256 i = 0; i < ms.length; i++) if (ms[i] == account) return i + 1;
        return 0;
    }
}
