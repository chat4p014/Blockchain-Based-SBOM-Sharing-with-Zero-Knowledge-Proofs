// SPDX-License-Identifier: MIT
pragma solidity ^0.8.2;

contract EligibilityVCRegistry {
    struct EligibilityVC {
        string id;
        string issuerDID;
        string subjectDID;
        string standards;
        uint256 issuedAt;
        bool valid;
    }

    mapping(string => EligibilityVC) private vcs;
    string[] private vcList;

    event VCIssued(string indexed vcId, string indexed issuerDID, string indexed subjectDID, string standards, uint256 timestamp);
    event VCRevoked(string indexed vcId, uint256 timestamp);

    function issueVC(
        string memory id,
        string memory issuerDID,
        string memory subjectDID,
        string memory standards
    ) public {
        require(bytes(id).length > 0, "VC ID cannot be empty");
        require(bytes(issuerDID).length > 0, "Issuer DID cannot be empty");
        require(bytes(subjectDID).length > 0, "Subject DID cannot be empty");
        require(bytes(standards).length > 0, "Standards cannot be empty");
        require(!vcs[id].valid, "VC already exists");

        vcs[id] = EligibilityVC({
            id: id,
            issuerDID: issuerDID,
            subjectDID: subjectDID,
            standards: standards,
            issuedAt: block.timestamp,
            valid: true
        });

        vcList.push(id);

        emit VCIssued(id, issuerDID, subjectDID, standards, block.timestamp);
    }

    function verifyVC(string memory id) public view returns (bool exists, EligibilityVC memory vc) {
        EligibilityVC memory stored = vcs[id];

        if (!stored.valid) {
            return (false, stored);
        }

        return (true, stored);
    }

    function revokeVC(string memory id) public {
        require(vcs[id].valid, "VC not valid");

        vcs[id].valid = false;

        emit VCRevoked(id, block.timestamp);
    }

    function getVCCount() public view returns (uint256) {
        return vcList.length;
    }
}
