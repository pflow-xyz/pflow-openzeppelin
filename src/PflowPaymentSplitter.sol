// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

// OpenZeppelin Contracts v4.9.6 (the last release with PaymentSplitter; v5.0 removed it). A SECOND pinned
// submodule, lib/openzeppelin-contracts-4.9, remapped as oz49/. Everything else in this repo is v5.1.0.
import {PaymentSplitter} from "oz49/finance/PaymentSplitter.sol";
import {IERC20} from "oz49/token/ERC20/IERC20.sol";
import {ERC20} from "oz49/token/ERC20/ERC20.sol";

contract PflowSplitToken is ERC20 {
    constructor() ERC20("Split", "SPL") {}

    function mint(address to, uint256 amount) external {
        _mint(to, amount);
    }
}

/// Device under test for pflow/PaymentSplitter: OpenZeppelin Contracts v4.9.6's PaymentSplitter, unmodified.
/// Ours: the constructor takes two payees and deploys the token, `fund` pays the splitter in it,
/// `releaseToken` is OZ's release(IERC20 token, address account) for that token, and the probes read the net's places.
contract PflowPaymentSplitter is PaymentSplitter {
    PflowSplitToken public immutable token;

    constructor(address payee1, uint256 shares1, address payee2, uint256 shares2)
        PaymentSplitter(_two(payee1, payee2), _twoN(shares1, shares2))
    {
        token = new PflowSplitToken();
    }

    function _two(address a, address b) private pure returns (address[] memory r) {
        r = new address[](2);
        r[0] = a;
        r[1] = b;
    }

    function _twoN(uint256 a, uint256 b) private pure returns (uint256[] memory r) {
        r = new uint256[](2);
        r[0] = a;
        r[1] = b;
    }

    function fund(uint256 amount) external {
        token.mint(address(this), amount);
    }

    function releaseToken(address account) external {
        release(IERC20(address(token)), account);
    }

    function walletBalanceOf() external view returns (uint256) {
        return token.balanceOf(address(this));
    }

    function fundedTotal() external view returns (uint256) {
        return token.totalSupply();
    }

    function totalReleasedToken() external view returns (uint256) {
        return totalReleased(IERC20(address(token)));
    }

    function releasedOf(address account) external view returns (uint256) {
        return released(IERC20(address(token)), account);
    }

    function tokenBalanceOf(address a) external view returns (uint256) {
        return token.balanceOf(a);
    }
}
