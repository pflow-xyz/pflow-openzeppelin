// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {ERC20Burnable} from "@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol";
import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";

/// The device under test for pflow/ERC20: OpenZeppelin Contracts v5.1.0's own
/// ERC20 + ERC20Burnable + AccessControl, composed the way the OZ wizard does
/// (mint gated by MINTER_ROLE). No logic of ours: only the constructor and the
/// one-line `mint`. Everything the traces exercise is OpenZeppelin's code.
contract PflowERC20 is ERC20, ERC20Burnable, AccessControl {
    bytes32 public constant MINTER_ROLE = keccak256("MINTER_ROLE");

    constructor(address admin, address minter) ERC20("Pflow", "PFL") {
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(MINTER_ROLE, minter);
    }

    function mint(address to, uint256 amount) public virtual onlyRole(MINTER_ROLE) {
        _mint(to, amount);
    }
}
