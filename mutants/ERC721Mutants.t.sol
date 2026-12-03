// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
import {PflowERC721} from "../src/PflowERC721.sol";
import {ERC721TracesTest} from "../test/generated/ERC721Traces.t.sol";

contract N1MintOpen is PflowERC721 {
    constructor(address a, address m) PflowERC721(a, m) {}
    function safeMint(address to, uint256 id) public override { _safeMint(to, id); } // forgot onlyRole
}
contract N2BurnUnchecked is PflowERC721 {
    constructor(address a, address m) PflowERC721(a, m) {}
    function burn(uint256 id) public override { _burn(id); } // anyone may burn anything
}
contract N3ApproveUnchecked is PflowERC721 {
    constructor(address a, address m) PflowERC721(a, m) {}
    function approve(address to, uint256 id) public override { _approve(to, id, address(0)); } // no owner/operator check
}
contract N4MintSkipsHook is PflowERC721 {
    constructor(address a, address m) PflowERC721(a, m) {}
    function safeMint(address to, uint256 id) public override onlyRole(MINTER_ROLE) { _mint(to, id); } // no onERC721Received
}
contract MutantN1 is ERC721TracesTest { function _newDut(address a, address m) internal override returns (PflowERC721) { return new N1MintOpen(a, m); } }
contract MutantN2 is ERC721TracesTest { function _newDut(address a, address m) internal override returns (PflowERC721) { return new N2BurnUnchecked(a, m); } }
contract MutantN3 is ERC721TracesTest { function _newDut(address a, address m) internal override returns (PflowERC721) { return new N3ApproveUnchecked(a, m); } }
contract MutantN4 is ERC721TracesTest { function _newDut(address a, address m) internal override returns (PflowERC721) { return new N4MintSkipsHook(a, m); } }
