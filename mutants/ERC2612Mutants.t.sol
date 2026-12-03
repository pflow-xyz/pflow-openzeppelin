// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
import {PflowERC2612} from "../src/PflowERC2612.sol";
import {ERC2612TracesTest} from "../test/generated/ERC2612Traces.t.sol";
import {ECDSA} from "@openzeppelin/contracts/utils/cryptography/ECDSA.sol";

contract R1PermitNoDeadline is PflowERC2612 {
    constructor(address a, address m) PflowERC2612(a, m) {}
    bytes32 private constant TYPEHASH = keccak256("Permit(address owner,address spender,uint256 value,uint256 nonce,uint256 deadline)");
    function permit(address o, address s, uint256 v, uint256 d, uint8 vv, bytes32 r, bytes32 ss) public override {
        bytes32 h = _hashTypedDataV4(keccak256(abi.encode(TYPEHASH, o, s, v, _useNonce(o), d)));
        address signer = ECDSA.recover(h, vv, r, ss);
        if (signer != o) revert ERC2612InvalidSigner(signer, o);
        _approve(o, s, v); // deadline never checked
    }
}
contract R2PermitNonceReuse is PflowERC2612 {
    constructor(address a, address m) PflowERC2612(a, m) {}
    bytes32 private constant TYPEHASH = keccak256("Permit(address owner,address spender,uint256 value,uint256 nonce,uint256 deadline)");
    function permit(address o, address s, uint256 v, uint256 d, uint8 vv, bytes32 r, bytes32 ss) public override {
        if (block.timestamp > d) revert ERC2612ExpiredSignature(d);
        bytes32 h = _hashTypedDataV4(keccak256(abi.encode(TYPEHASH, o, s, v, nonces(o), d))); // nonce read, never consumed
        address signer = ECDSA.recover(h, vv, r, ss);
        if (signer != o) revert ERC2612InvalidSigner(signer, o);
        _approve(o, s, v);
    }
}
contract R3MintOpen is PflowERC2612 {
    constructor(address a, address m) PflowERC2612(a, m) {}
    function mint(address to, uint256 v) public override { _mint(to, v); }
}
contract MutantR1 is ERC2612TracesTest { function _newDut(address a, address m) internal override returns (PflowERC2612) { return new R1PermitNoDeadline(a, m); } }
contract MutantR2 is ERC2612TracesTest { function _newDut(address a, address m) internal override returns (PflowERC2612) { return new R2PermitNonceReuse(a, m); } }
contract MutantR3 is ERC2612TracesTest { function _newDut(address a, address m) internal override returns (PflowERC2612) { return new R3MintOpen(a, m); } }
