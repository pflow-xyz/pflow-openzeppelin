// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {Governor} from "@openzeppelin/contracts/governance/Governor.sol";
import {GovernorSettings} from "@openzeppelin/contracts/governance/extensions/GovernorSettings.sol";
import {GovernorCountingSimple} from "@openzeppelin/contracts/governance/extensions/GovernorCountingSimple.sol";
import {GovernorVotes} from "@openzeppelin/contracts/governance/extensions/GovernorVotes.sol";
import {IVotes} from "@openzeppelin/contracts/governance/utils/IVotes.sol";
import {IERC5805} from "@openzeppelin/contracts/interfaces/IERC5805.sol";

/// The voting token. Voting power is not what is under test (the net takes weights as bindings, like a view),
/// so this token reports whatever weight the test sets for an account, at every timepoint. The clock is the
/// block number, which is what OZ's ERC20Votes reports by default.
contract PflowVotes is IERC5805 {
    mapping(address => uint256) public weight;

    function setWeight(address a, uint256 w) external {
        weight[a] = w;
    }

    function clock() external view returns (uint48) {
        return uint48(block.number);
    }

    // solhint-disable-next-line func-name-mixedcase
    function CLOCK_MODE() external pure returns (string memory) {
        return "mode=blocknumber&from=default";
    }

    function getVotes(address a) external view returns (uint256) {
        return weight[a];
    }

    function getPastVotes(address a, uint256) external view returns (uint256) {
        return weight[a];
    }

    function getPastTotalSupply(uint256) external pure returns (uint256) {
        return 0;
    }

    function delegates(address) external pure returns (address) {
        return address(0);
    }

    function delegate(address) external pure {}

    function delegateBySig(address, uint256, uint256, uint8, bytes32, bytes32) external pure {}
}

/// Device under test for pflow/Governor: OpenZeppelin Contracts v5.1.0's Governor with GovernorSettings,
/// GovernorCountingSimple and GovernorVotes, unmodified, as the wizard composes them (plus a constant quorum).
///
/// Differences, all in glue: `hashProposal` returns the id the test encoded into calldatas[0] (the net takes
/// proposal ids as bindings; the real id is a hash of the whole proposal), the `p*` functions set the voter's
/// weight on the mock token then call OZ's own propose / castVote / cancel / execute as an internal call (so
/// _msgSender() is still the caller), and the probes read the net's places through OZ's views.
contract PflowGovernor is Governor, GovernorSettings, GovernorCountingSimple, GovernorVotes {
    PflowVotes public immutable votesToken;
    uint256 private immutable _quorum;

    constructor(uint48 delay, uint32 period, uint256 threshold, uint256 quorumVotes_)
        Governor("Pflow")
        GovernorSettings(delay, period, threshold)
        GovernorVotes(new PflowVotes())
    {
        votesToken = PflowVotes(address(token()));
        _quorum = quorumVotes_;
    }

    function quorum(uint256) public view override returns (uint256) {
        return _quorum;
    }

    function hashProposal(address[] memory, uint256[] memory, bytes[] memory calldatas, bytes32)
        public
        pure
        override
        returns (uint256)
    {
        return abi.decode(calldatas[0], (uint256));
    }

    // ---- glue: one-element proposals whose calldata carries the net's id
    function _t() private pure returns (address[] memory r) {
        r = new address[](1);
        r[0] = address(0x7a46);
    }

    function _v() private pure returns (uint256[] memory r) {
        r = new uint256[](1);
    }

    function _c(uint256 id) private pure returns (bytes[] memory r) {
        r = new bytes[](1);
        r[0] = abi.encode(id);
    }

    function pPropose(uint256 id, uint256 proposerVotes) external {
        votesToken.setWeight(_msgSender(), proposerVotes);
        propose(_t(), _v(), _c(id), "p");
    }

    function pVote(uint256 id, uint8 support, uint256 weight) external {
        votesToken.setWeight(_msgSender(), weight);
        castVote(id, support);
    }

    function pCancel(uint256 id) external {
        cancel(_t(), _v(), _c(id), keccak256("p"));
    }

    function pExecute(uint256 id) external {
        execute(_t(), _v(), _c(id), keccak256("p"));
    }

    // ---- probes
    function executedOf(uint256 id) external view returns (bool) {
        return proposalSnapshot(id) != 0 && state(id) == ProposalState.Executed;
    }

    function canceledOf(uint256 id) external view returns (bool) {
        return proposalSnapshot(id) != 0 && state(id) == ProposalState.Canceled;
    }

    function againstOf(uint256 id) external view returns (uint256 a) {
        (a,,) = proposalVotes(id);
    }

    function forOf(uint256 id) external view returns (uint256 f) {
        (, f,) = proposalVotes(id);
    }

    function abstainOf(uint256 id) external view returns (uint256 x) {
        (,, x) = proposalVotes(id);
    }

    // ---- the diamond: the extensions' overrides, as the wizard writes them
    function votingDelay() public view override(Governor, GovernorSettings) returns (uint256) {
        return super.votingDelay();
    }

    function votingPeriod() public view override(Governor, GovernorSettings) returns (uint256) {
        return super.votingPeriod();
    }

    function proposalThreshold() public view override(Governor, GovernorSettings) returns (uint256) {
        return super.proposalThreshold();
    }
}
