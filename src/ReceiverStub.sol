// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {IERC721Receiver} from "@openzeppelin/contracts/token/ERC721/IERC721Receiver.sol";
import {IERC1363Receiver} from "@openzeppelin/contracts/interfaces/IERC1363Receiver.sol";
import {IERC1363Spender} from "@openzeppelin/contracts/interfaces/IERC1363Spender.sol";
import {IERC1155Receiver} from "@openzeppelin/contracts/token/ERC1155/IERC1155Receiver.sol";

/// The `receiverAccepted` binding of a safe* transition, made concrete. The traces give an
/// address and a verdict; the test etches this runtime code on the address and sets slot 0
/// (accept) so the real OpenZeppelin hook call sees a contract that accepts or refuses.
/// Refusing = returning a selector that is not the magic value (what OZ checks), which OZ turns
/// into ERC721InvalidReceiver / ERC1155InvalidReceiver.
contract ReceiverStub is IERC721Receiver, IERC1155Receiver, IERC1363Receiver, IERC1363Spender {
    bool public accept; // slot 0

    constructor(bool a) {
        accept = a;
    }

    function onERC721Received(address, address, uint256, bytes calldata) external view returns (bytes4) {
        return accept ? IERC721Receiver.onERC721Received.selector : bytes4(0xdeadbeef);
    }

    function onERC1155Received(address, address, uint256, uint256, bytes calldata) external view returns (bytes4) {
        return accept ? IERC1155Receiver.onERC1155Received.selector : bytes4(0xdeadbeef);
    }

    function onERC1155BatchReceived(address, address, uint256[] calldata, uint256[] calldata, bytes calldata)
        external
        view
        returns (bytes4)
    {
        return accept ? IERC1155Receiver.onERC1155BatchReceived.selector : bytes4(0xdeadbeef);
    }

    function onTransferReceived(address, address, uint256, bytes calldata) external view returns (bytes4) {
        return accept ? IERC1363Receiver.onTransferReceived.selector : bytes4(0xdeadbeef);
    }

    function onApprovalReceived(address, uint256, bytes calldata) external view returns (bytes4) {
        return accept ? IERC1363Spender.onApprovalReceived.selector : bytes4(0xdeadbeef);
    }

    function supportsInterface(bytes4 id) external pure returns (bool) {
        return id == type(IERC721Receiver).interfaceId || id == type(IERC1155Receiver).interfaceId || id == 0x01ffc9a7;
    }
}
