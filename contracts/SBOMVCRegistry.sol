// SPDX-License-Identifier: MIT
pragma solidity ^0.8.2;

contract SBOMVCRegistry {
    struct SBOMVC {
        string id;
        string issuerDID;
        string sbomHash;
        string merkleRoot;
        string disclosureType;
        string zkpPublicKey;
        uint256 issuedAt;
        bool valid;
    }

    mapping(string => SBOMVC) private vcs;
    string[] private vcList;

    event SBOMVCIssued(
        string indexed vcId,
        string indexed issuerDID,
        string sbomHash,
        string merkleRoot,
        string disclosureType,
        uint256 timestamp
    );
    event SBOMVCRevoked(string indexed vcId, uint256 timestamp);

    function issueVC(
        string memory id,
        string memory issuerDID,
        string memory sbomHash,
        string memory merkleRoot,
        string memory disclosureType,
        string memory zkpPublicKey
    ) public {
        require(bytes(id).length > 0, "VC ID cannot be empty");
        require(bytes(issuerDID).length > 0, "Issuer DID cannot be empty");
        require(bytes(sbomHash).length > 0, "SBOM hash cannot be empty");
        require(bytes(merkleRoot).length > 0, "Merkle root cannot be empty");
        require(bytes(disclosureType).length > 0, "Disclosure type cannot be empty");
        require(!vcs[id].valid, "VC already exists");

        vcs[id] = SBOMVC({
            id: id,
            issuerDID: issuerDID,
            sbomHash: sbomHash,
            merkleRoot: merkleRoot,
            disclosureType: disclosureType,
            zkpPublicKey: zkpPublicKey,
            issuedAt: block.timestamp,
            valid: true
        });

        vcList.push(id);

        emit SBOMVCIssued(
            id,
            issuerDID,
            sbomHash,
            merkleRoot,
            disclosureType,
            block.timestamp
        );
    }

    function verifyVC(string memory id) public view returns (bool exists, SBOMVC memory vc) {
        SBOMVC memory stored = vcs[id];

        if (!stored.valid) {
            return (false, stored);
        }

        return (true, stored);
    }

    function revokeVC(string memory id) public {
        require(vcs[id].valid, "VC not valid");

        vcs[id].valid = false;

        emit SBOMVCRevoked(id, block.timestamp);
    }

    function getVCCount() public view returns (uint256) {
        return vcList.length;
    }

    function getSBOMHash(string memory id) public view returns (string memory hash) {
        require(vcs[id].valid, "VC not valid");
        return vcs[id].sbomHash;
    }

    function getMerkleRoot(string memory id) public view returns (string memory root) {
        require(vcs[id].valid, "VC not valid");
        return vcs[id].merkleRoot;
    }
}
