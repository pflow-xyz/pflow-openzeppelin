// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {ERC721} from "@openzeppelin/contracts/token/ERC721/ERC721.sol";
import {ERC721Burnable} from "@openzeppelin/contracts/token/ERC721/extensions/ERC721Burnable.sol";
import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";

/// Device under test for pflow/ERC721: OpenZeppelin Contracts v5.1.0's ERC721 + ERC721Burnable +
/// AccessControl, composed as the OZ wizard does (safeMint gated by MINTER_ROLE). The two probes
/// only re-express OZ's internal views for tokens that do not exist (ownerOf and getApproved
/// revert for them; the net's `owners` / `tokenApprovals` places read the zero address).
contract PflowERC721 is ERC721, ERC721Burnable, AccessControl {
    bytes32 public constant MINTER_ROLE = keccak256("MINTER_ROLE");

    constructor(address admin, address minter) ERC721("Pflow", "PFL") {
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(MINTER_ROLE, minter);
    }

    function safeMint(address to, uint256 tokenId) public virtual onlyRole(MINTER_ROLE) {
        _safeMint(to, tokenId);
    }

    function ownerOrZero(uint256 tokenId) external view returns (address) {
        return _ownerOf(tokenId);
    }

    function approvedOrZero(uint256 tokenId) external view returns (address) {
        return _getApproved(tokenId);
    }

    /// balanceOf(address(0)) reverts in OZ (ERC721InvalidOwner); the net's `balances` place reads 0.
    function balanceOrZero(address owner) external view returns (uint256) {
        return owner == address(0) ? 0 : balanceOf(owner);
    }

    function supportsInterface(bytes4 id) public view override(ERC721, AccessControl) returns (bool) {
        return super.supportsInterface(id);
    }
}
