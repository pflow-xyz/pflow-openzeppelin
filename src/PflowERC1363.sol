// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {ERC20Burnable} from "@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol";
import {ERC1363} from "@openzeppelin/contracts/token/ERC20/extensions/ERC1363.sol";
import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";

/// Device under test for pflow/ERC1363: OpenZeppelin Contracts v5.1.0's ERC20 + ERC20Burnable +
/// ERC1363 + AccessControl (mint gated by MINTER_ROLE). No logic of ours but the constructor and mint.
contract PflowERC1363 is ERC20, ERC20Burnable, ERC1363, AccessControl {
    bytes32 public constant MINTER_ROLE = keccak256("MINTER_ROLE");

    constructor(address admin, address minter) ERC20("Pflow", "PFL") {
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(MINTER_ROLE, minter);
    }

    function mint(address to, uint256 amount) public virtual onlyRole(MINTER_ROLE) {
        _mint(to, amount);
    }

    function supportsInterface(bytes4 id) public view override(ERC1363, AccessControl) returns (bool) {
        return super.supportsInterface(id);
    }
}
