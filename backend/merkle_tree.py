"""
Merkle Tree Implementation for SBOM Selective Disclosure.
Supports building a Merkle tree from SBOM components and generating/verifying inclusion proofs.
"""

import hashlib
import json
from typing import List, Tuple, Optional


def sha256_hash(data: str) -> str:
    """Compute SHA-256 hash of a string."""
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def hash_pair(left: str, right: str) -> str:
    """Hash two child nodes to produce a parent node."""
    return sha256_hash(left + right)


class MerkleTree:
    """
    Merkle Tree for SBOM component hashing.

    Each leaf corresponds to a single SBOM attribute (e.g., component name,
    version, supplier). Internal nodes are SHA-256 hashes of their children.
    """

    def __init__(self, leaves: List[str]):
        """
        Build a Merkle tree from a list of leaf data strings.

        Args:
            leaves: Raw data for each leaf node (will be hashed).
        """
        if not leaves:
            raise ValueError("Cannot build Merkle tree from empty list")

        self.original_leaves = leaves
        self.leaf_hashes = [sha256_hash(leaf) for leaf in leaves]
        self.layers: List[List[str]] = []
        self._build()

    def _build(self):
        """Construct the tree bottom-up."""
        current_layer = list(self.leaf_hashes)
        self.layers.append(current_layer)

        while len(current_layer) > 1:
            next_layer = []
            for i in range(0, len(current_layer), 2):
                left = current_layer[i]
                # If odd number of nodes, duplicate the last one
                right = current_layer[i + 1] if i + 1 < len(current_layer) else current_layer[i]
                next_layer.append(hash_pair(left, right))
            current_layer = next_layer
            self.layers.append(current_layer)

    @property
    def root(self) -> str:
        """Return the Merkle root hash."""
        return self.layers[-1][0]

    def get_proof(self, index: int) -> List[Tuple[str, str]]:
        """
        Generate a Merkle proof (authentication path) for the leaf at `index`.

        Returns:
            List of (sibling_hash, direction) tuples where direction is 'L' or 'R'.
        """
        if index < 0 or index >= len(self.leaf_hashes):
            raise IndexError(f"Leaf index {index} out of range")

        proof = []
        idx = index
        for layer in self.layers[:-1]:  # all layers except root
            if idx % 2 == 0:
                sibling_idx = idx + 1
                direction = 'R'  # sibling is to the right
            else:
                sibling_idx = idx - 1
                direction = 'L'  # sibling is to the left

            if sibling_idx < len(layer):
                proof.append((layer[sibling_idx], direction))
            else:
                proof.append((layer[idx], direction))

            idx //= 2

        return proof

    @staticmethod
    def verify_proof(leaf_data: str, proof: List[Tuple[str, str]], root: str) -> bool:
        """
        Verify a Merkle proof.

        Args:
            leaf_data: The original leaf data string.
            proof: The authentication path.
            root: The expected Merkle root.

        Returns:
            True if the proof is valid.
        """
        current_hash = sha256_hash(leaf_data)
        for sibling_hash, direction in proof:
            if direction == 'R':
                current_hash = hash_pair(current_hash, sibling_hash)
            else:
                current_hash = hash_pair(sibling_hash, current_hash)
        return current_hash == root

    def display(self):
        """Print a visual representation of the tree."""
        print(f"\n{'='*60}")
        print(f"Merkle Tree ({len(self.leaf_hashes)} leaves, {len(self.layers)} layers)")
        print(f"{'='*60}")
        for i, layer in enumerate(reversed(self.layers)):
            level = len(self.layers) - 1 - i
            label = "Root" if level == len(self.layers) - 1 else f"L{level}"
            indent = "  " * i
            for j, node in enumerate(layer):
                print(f"{indent}[{label}:{j}] {node[:16]}...")
        print(f"{'='*60}\n")


def build_sbom_merkle_tree(sbom: dict) -> MerkleTree:
    """
    Build a Merkle tree from a CycloneDX-style SBOM JSON.

    Each component's key attributes become individual leaves, enabling
    fine-grained selective disclosure.
    """
    leaves = []
    for comp in sbom.get("components", []):
        # Each attribute of each component becomes a separate leaf
        for key in ["name", "version", "supplier", "type", "purl", "license"]:
            value = comp.get(key, "")
            leaf_data = json.dumps({"component": comp.get("name", ""), "field": key, "value": value})
            leaves.append(leaf_data)
    return MerkleTree(leaves)


if __name__ == "__main__":
    # Demo: build a Merkle tree from sample SBOM components
    sample_sbom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.4",
        "components": [
            {"name": "openssl", "version": "3.0.8", "supplier": "OpenSSL Project",
             "type": "library", "purl": "pkg:generic/openssl@3.0.8", "license": "Apache-2.0"},
            {"name": "log4j", "version": "2.17.1", "supplier": "Apache Foundation",
             "type": "library", "purl": "pkg:maven/org.apache.logging.log4j/log4j-core@2.17.1", "license": "Apache-2.0"},
            {"name": "numpy", "version": "1.24.0", "supplier": "NumPy Developers",
             "type": "library", "purl": "pkg:pypi/numpy@1.24.0", "license": "BSD-3-Clause"},
        ]
    }

    tree = build_sbom_merkle_tree(sample_sbom)
    tree.display()
    print(f"Merkle Root: {tree.root}")

    # Generate and verify a proof for the first leaf
    proof = tree.get_proof(0)
    leaf_data = tree.original_leaves[0]
    print(f"\nProof for leaf 0: {json.loads(leaf_data)}")
    print(f"Proof path ({len(proof)} steps):")
    for sibling, direction in proof:
        print(f"  Sibling: {sibling[:16]}... Direction: {direction}")

    valid = MerkleTree.verify_proof(leaf_data, proof, tree.root)
    print(f"\nVerification result: {'VALID' if valid else 'INVALID'}")

    # Demonstrate tampered proof detection
    tampered_data = leaf_data.replace("openssl", "malicious-lib")
    tampered_valid = MerkleTree.verify_proof(tampered_data, proof, tree.root)
    print(f"Tampered verification: {'VALID' if tampered_valid else 'INVALID (tamper detected!)'}")
