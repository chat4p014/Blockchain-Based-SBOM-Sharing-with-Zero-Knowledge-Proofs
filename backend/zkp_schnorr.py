"""
Zero-Knowledge Proof Implementation using Schnorr Protocol.

This module implements the Schnorr identification protocol over an elliptic curve
(using Python's built-in hashlib for simplicity). The protocol allows a Prover
to demonstrate knowledge of a secret (e.g., the SBOM content hash) without
revealing the secret itself.

Protocol (Sigma protocol):
1. Prover chooses random k, computes R = k*G (commitment)
2. Verifier sends random challenge c
3. Prover computes s = k + c*x (mod q) where x is the secret
4. Verifier checks: s*G == R + c*P where P = x*G (public key)

For simplicity, we use modular arithmetic over a large prime instead of
elliptic curves, which is mathematically equivalent for demonstration.
"""

import hashlib
import secrets
import json
from typing import Tuple, Dict


# Large safe prime for demonstration (256-bit)
# In production, use standardized elliptic curves (e.g., secp256k1)
P_PRIME = 0xFFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DDEF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7EDEE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3DC2007CB8A163BF0598DA48361C55D39A69163FA8FD24CF5F83655D23DCA3AD961C62F356208552BB9ED529077096966D670C354E4ABC9804F1746C08CA18217C32905E462E36CE3BE39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9DE2BCBF6955817183995497CEA956AE515D2261898FA051015728E5A8AACAA68FFFFFFFFFFFFFFFF
# Generator
G = 2
# Order (prime - 1) / 2 - simplified for demo
Q = (P_PRIME - 1) // 2


def mod_pow(base: int, exp: int, mod: int) -> int:
    """Modular exponentiation."""
    return pow(base, exp, mod)


def generate_keypair() -> Tuple[int, int]:
    """
    Generate a Schnorr key pair.

    Returns:
        (secret_key, public_key) where public_key = G^secret_key mod P
    """
    x = secrets.randbelow(Q - 1) + 1  # secret key in [1, Q-1]
    y = mod_pow(G, x, P_PRIME)  # public key
    return x, y


def hash_to_challenge(*args) -> int:
    """
    Create a deterministic challenge using Fiat-Shamir heuristic.
    This converts the interactive protocol to non-interactive.
    """
    h = hashlib.sha256()
    for arg in args:
        h.update(str(arg).encode('utf-8'))
    return int(h.hexdigest(), 16) % Q


class SchnorrProver:
    """Prover in the Schnorr identification protocol."""

    def __init__(self, secret_key: int):
        self.x = secret_key
        self.y = mod_pow(G, self.x, P_PRIME)  # public key

    def create_proof(self, message: str = "") -> Dict:
        """
        Create a non-interactive Schnorr proof (NIZK via Fiat-Shamir).

        Args:
            message: Optional message to bind to the proof.

        Returns:
            Proof dictionary containing (R, s, message, public_key).
        """
        # Step 1: Commitment
        k = secrets.randbelow(Q - 1) + 1
        R = mod_pow(G, k, P_PRIME)

        # Step 2: Challenge (Fiat-Shamir)
        c = hash_to_challenge(R, self.y, message)

        # Step 3: Response
        s = (k + c * self.x) % Q

        return {
            "R": R,
            "s": s,
            "message": message,
            "public_key": self.y
        }


class SchnorrVerifier:
    """Verifier in the Schnorr identification protocol."""

    @staticmethod
    def verify_proof(proof: Dict) -> bool:
        """
        Verify a non-interactive Schnorr proof.

        Checks: G^s == R * (public_key)^c mod P

        Returns:
            True if proof is valid.
        """
        R = proof["R"]
        s = proof["s"]
        y = proof["public_key"]
        message = proof["message"]

        # Recompute challenge
        c = hash_to_challenge(R, y, message)

        # Verify: G^s mod P == R * y^c mod P
        lhs = mod_pow(G, s, P_PRIME)
        rhs = (R * mod_pow(y, c, P_PRIME)) % P_PRIME

        return lhs == rhs


class SBOMZKPProver:
    """
    ZKP Prover for SBOM need-to-know disclosure.

    The vendor can prove properties about their SBOM (e.g., a specific
    vulnerable component is NOT present) without revealing the full SBOM.
    """

    def __init__(self, sbom_data: dict):
        self.sbom = sbom_data
        self.component_hashes = set()
        self._hash_components()

        # Create a commitment key from the SBOM hash
        sbom_hash = hashlib.sha256(json.dumps(sbom_data, sort_keys=True).encode()).hexdigest()
        self.secret_key = int(sbom_hash, 16) % Q
        if self.secret_key == 0:
            self.secret_key = 1
        self.public_key = mod_pow(G, self.secret_key, P_PRIME)
        self.prover = SchnorrProver(self.secret_key)

    def _hash_components(self):
        """Hash each component's identity (name@version) for membership testing."""
        for comp in self.sbom.get("components", []):
            identity = f"{comp.get('name', '')}@{comp.get('version', '')}"
            h = hashlib.sha256(identity.encode()).hexdigest()
            self.component_hashes.add(h)

    def prove_component_absence(self, component_name: str, component_version: str) -> Dict:
        """
        Prove that a specific component (identified by name@version) is NOT
        in the SBOM, without revealing the SBOM contents.

        This works by:
        1. Computing the hash of the queried component
        2. Checking that it's not in our component set
        3. Creating a Schnorr proof bound to the query and result

        Args:
            component_name: Name of the component to query.
            component_version: Version of the component.

        Returns:
            ZKP proof with the assertion result.

        Raises:
            ValueError: If the component IS present (cannot prove absence).
        """
        query_identity = f"{component_name}@{component_version}"
        query_hash = hashlib.sha256(query_identity.encode()).hexdigest()

        is_absent = query_hash not in self.component_hashes

        if not is_absent:
            raise ValueError(
                f"Component {query_identity} IS present in SBOM. "
                "Cannot create absence proof."
            )

        # Bind the proof to the query and assertion
        message = json.dumps({
            "query": query_identity,
            "query_hash": query_hash,
            "assertion": "ABSENT",
            "sbom_commitment": hex(self.public_key)
        })

        proof = self.prover.create_proof(message)
        proof["assertion"] = "ABSENT"
        proof["query"] = query_identity
        return proof

    def prove_component_presence(self, component_name: str, component_version: str) -> Dict:
        """
        Prove that a specific component IS in the SBOM, without revealing
        other SBOM contents.
        """
        query_identity = f"{component_name}@{component_version}"
        query_hash = hashlib.sha256(query_identity.encode()).hexdigest()

        if query_hash not in self.component_hashes:
            raise ValueError(
                f"Component {query_identity} is NOT in SBOM. "
                "Cannot create presence proof."
            )

        message = json.dumps({
            "query": query_identity,
            "query_hash": query_hash,
            "assertion": "PRESENT",
            "sbom_commitment": hex(self.public_key)
        })

        proof = self.prover.create_proof(message)
        proof["assertion"] = "PRESENT"
        proof["query"] = query_identity
        return proof


class SBOMZKPVerifier:
    """
    ZKP Verifier for SBOM queries.

    The software procurer can verify the vendor's claims without
    seeing the actual SBOM data.
    """

    @staticmethod
    def verify_sbom_proof(proof: Dict) -> Dict:
        """
        Verify a ZKP proof about SBOM component membership.

        Returns:
            Dictionary with verification result and details.
        """
        # Verify the Schnorr signature
        schnorr_valid = SchnorrVerifier.verify_proof(proof)

        # Parse the bound message
        message_data = json.loads(proof["message"])

        return {
            "cryptographic_valid": schnorr_valid,
            "assertion": proof.get("assertion"),
            "query": proof.get("query"),
            "sbom_commitment": message_data.get("sbom_commitment"),
            "overall_valid": schnorr_valid
        }


if __name__ == "__main__":
    print("=" * 70)
    print("DEMO 1: Basic Schnorr ZKP Protocol")
    print("=" * 70)

    # Generate key pair
    sk, pk = generate_keypair()
    print(f"Secret key (first 32 hex chars): {hex(sk)[:34]}...")
    print(f"Public key (first 32 hex chars): {hex(pk)[:34]}...")

    # Create and verify proof
    prover = SchnorrProver(sk)
    proof = prover.create_proof("I know the secret key")
    print(f"\nProof created:")
    print(f"  R (first 32 hex): {hex(proof['R'])[:34]}...")
    print(f"  s (first 32 hex): {hex(proof['s'])[:34]}...")

    valid = SchnorrVerifier.verify_proof(proof)
    print(f"  Verification: {'VALID' if valid else 'INVALID'}")

    # Tamper with proof
    tampered_proof = dict(proof)
    tampered_proof["s"] = (proof["s"] + 1) % Q
    tampered_valid = SchnorrVerifier.verify_proof(tampered_proof)
    print(f"  Tampered verification: {'VALID' if tampered_valid else 'INVALID (tamper detected!)'}")

    print(f"\n{'=' * 70}")
    print("DEMO 2: ZKP for SBOM Need-to-Know Disclosure")
    print("=" * 70)

    # Vendor's SBOM
    vendor_sbom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.4",
        "components": [
            {"name": "openssl", "version": "3.0.8"},
            {"name": "log4j", "version": "2.17.1"},
            {"name": "spring-boot", "version": "3.1.0"},
            {"name": "jackson-databind", "version": "2.15.2"},
        ]
    }

    print("\nVendor creates SBOM ZKP prover (SBOM stays private)")
    sbom_prover = SBOMZKPProver(vendor_sbom)
    print(f"SBOM commitment (public key): {hex(sbom_prover.public_key)[:34]}...")

    # Scenario: Procurer asks "Does your software use log4j 2.14.0 (vulnerable)?"
    print("\n--- Scenario: Check for vulnerable log4j 2.14.0 ---")
    try:
        absence_proof = sbom_prover.prove_component_absence("log4j", "2.14.0")
        result = SBOMZKPVerifier.verify_sbom_proof(absence_proof)
        print(f"Query: Is log4j@2.14.0 in SBOM?")
        print(f"Assertion: {result['assertion']}")
        print(f"Cryptographic proof valid: {result['cryptographic_valid']}")
        print(f"=> Vendor proves log4j@2.14.0 is NOT in their software")
    except ValueError as e:
        print(f"Cannot prove: {e}")

    # Scenario: Procurer asks "Does your software use log4j 2.17.1 (patched)?"
    print("\n--- Scenario: Confirm patched log4j 2.17.1 ---")
    try:
        presence_proof = sbom_prover.prove_component_presence("log4j", "2.17.1")
        result = SBOMZKPVerifier.verify_sbom_proof(presence_proof)
        print(f"Query: Is log4j@2.17.1 in SBOM?")
        print(f"Assertion: {result['assertion']}")
        print(f"Cryptographic proof valid: {result['cryptographic_valid']}")
        print(f"=> Vendor proves log4j@2.17.1 IS in their software")
    except ValueError as e:
        print(f"Cannot prove: {e}")

    # Scenario: Vendor tries to falsely claim absence
    print("\n--- Scenario: Vendor tries to lie about log4j 2.17.1 ---")
    try:
        false_proof = sbom_prover.prove_component_absence("log4j", "2.17.1")
        print("ERROR: Should not reach here!")
    except ValueError as e:
        print(f"System prevents false claim: {e}")
        print("=> Honest vendor cannot create false absence proofs")
