// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
import {PflowERC1155} from "../src/PflowERC1155.sol";
import {ERC1155} from "@openzeppelin/contracts/token/ERC1155/ERC1155.sol";
import {ERC1155TracesTest} from "../test/generated/ERC1155Traces.t.sol";

contract P1MintOpen is PflowERC1155 {
    constructor(address a, address m) PflowERC1155(a, m) {}
    function mint(address to, uint256 id, uint256 v, bytes memory d) public override { _mint(to, id, v, d); }
}
contract P2BurnUnchecked is PflowERC1155 {
    constructor(address a, address m) PflowERC1155(a, m) {}
    function burn(address acc, uint256 id, uint256 v) public override { _burn(acc, id, v); }
}
contract P3TransferUnchecked is PflowERC1155 {
    constructor(address a, address m) PflowERC1155(a, m) {}
    function safeTransferFrom(address from, address to, uint256 id, uint256 v, bytes memory d) public override(ERC1155) { _safeTransferFrom(from, to, id, v, d); }
}
contract P4BatchBurnUnchecked is PflowERC1155 {
    constructor(address a, address m) PflowERC1155(a, m) {}
    function burnBatch(address acc, uint256[] memory ids, uint256[] memory vs) public override { _burnBatch(acc, ids, vs); }
}
contract MutantP1 is ERC1155TracesTest { function _newDut(address a, address m) internal override returns (PflowERC1155) { return new P1MintOpen(a, m); } }
contract MutantP2 is ERC1155TracesTest { function _newDut(address a, address m) internal override returns (PflowERC1155) { return new P2BurnUnchecked(a, m); } }
contract MutantP3 is ERC1155TracesTest { function _newDut(address a, address m) internal override returns (PflowERC1155) { return new P3TransferUnchecked(a, m); } }
contract MutantP4 is ERC1155TracesTest { function _newDut(address a, address m) internal override returns (PflowERC1155) { return new P4BatchBurnUnchecked(a, m); } }
