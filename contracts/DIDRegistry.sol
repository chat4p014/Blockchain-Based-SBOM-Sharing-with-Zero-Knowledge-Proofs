// SPDX-License-Identifier: MIT
pragma solidity ^0.8.2;

contract DIDRegistry {
    struct DIDDocument {
        address owner;
        string publicKey;
        string role;
        bool active;
        uint256 createdAt;
    }

    mapping(string => DIDDocument) private dids;
    string[] private didList;

    event DIDRegistered(string indexed did, address indexed owner, string role, uint256 timestamp);
    event DIDDeactivated(string indexed did, address indexed owner, uint256 timestamp);

    function registerDID(string memory did, string memory publicKey, string memory role) public {
        require(bytes(did).length > 0, "DID cannot be empty");
        require(bytes(publicKey).length > 0, "Public key cannot be empty");
        require(bytes(role).length > 0, "Role cannot be empty");
        require(!dids[did].active, "DID already registered");

        dids[did] = DIDDocument({
            owner: msg.sender,
            publicKey: publicKey,
            role: role,
            active: true,
            createdAt: block.timestamp
        });

        didList.push(did);

        emit DIDRegistered(did, msg.sender, role, block.timestamp);
    }

    function resolveDID(string memory did) public view returns (bool exists, address owner, string memory publicKey, string memory role, uint256 createdAt) {
        DIDDocument memory doc = dids[did];

        if (!doc.active) {
            return (false, address(0), "", "", 0);
        }

        return (true, doc.owner, doc.publicKey, doc.role, doc.createdAt);
    }

    function deactivateDID(string memory did) public {
        DIDDocument storage doc = dids[did];
        require(doc.active, "DID not active");
        require(doc.owner == msg.sender, "Only DID owner can deactivate");

        doc.active = false;

        emit DIDDeactivated(did, msg.sender, block.timestamp);
    }

    function isDIDActive(string memory did) public view returns (bool) {
        return dids[did].active;
    }

    function getDIDCount() public view returns (uint256) {
        return didList.length;
    }
}
