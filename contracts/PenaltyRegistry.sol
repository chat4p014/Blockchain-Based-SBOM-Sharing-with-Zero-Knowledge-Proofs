// SPDX-License-Identifier: MIT
pragma solidity ^0.8.2;

contract PenaltyRegistry {
    struct Penalty {
        string reporter;
        string vcId;
        string reason;
        uint256 timestamp;
    }

    Penalty[] private penalties;

    event ViolationReported(
        string indexed reporter,
        string indexed vcId,
        string reason,
        uint256 timestamp
    );

    function reportViolation(
        string memory reporter,
        string memory vcId,
        string memory reason
    ) public {
        require(bytes(reporter).length > 0, "Reporter cannot be empty");
        require(bytes(vcId).length > 0, "VC ID cannot be empty");
        require(bytes(reason).length > 0, "Reason cannot be empty");

        Penalty memory penalty = Penalty({
            reporter: reporter,
            vcId: vcId,
            reason: reason,
            timestamp: block.timestamp
        });

        penalties.push(penalty);

        emit ViolationReported(reporter, vcId, reason, block.timestamp);
    }

    function getPenalties(string memory vcId) public view returns (Penalty[] memory) {
        uint256 count = 0;
        for (uint256 i = 0; i < penalties.length; i++) {
            if (keccak256(abi.encodePacked(penalties[i].vcId)) == keccak256(abi.encodePacked(vcId))) {
                count++;
            }
        }

        Penalty[] memory result = new Penalty[](count);
        uint256 index = 0;
        for (uint256 i = 0; i < penalties.length; i++) {
            if (keccak256(abi.encodePacked(penalties[i].vcId)) == keccak256(abi.encodePacked(vcId))) {
                result[index] = penalties[i];
                index++;
            }
        }

        return result;
    }

    function getTotalPenalties() public view returns (uint256) {
        return penalties.length;
    }

    function getPenalty(uint256 index) public view returns (Penalty memory) {
        require(index < penalties.length, "Index out of bounds");
        return penalties[index];
    }
}
