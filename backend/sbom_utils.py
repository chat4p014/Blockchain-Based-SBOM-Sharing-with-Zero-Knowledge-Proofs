"""
SBOM Generation Utilities - CycloneDX 1.4 Format.

Generates realistic Software Bill of Materials in valid CycloneDX 1.4 JSON format
with proper component hashing and metadata.
"""

import json
import hashlib
import os
from datetime import datetime
from typing import Dict, List, Optional
import uuid


def sha256_hash(data: str) -> str:
    """Compute SHA-256 hash."""
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def generate_sbom_from_packages(packages_list: List[Dict]) -> Dict:
    """
    Generate CycloneDX 1.4 SBOM from a list of packages.

    Args:
        packages_list: List of dicts with keys: name, version, supplier, type, license, group, purl

    Returns:
        Valid CycloneDX 1.4 JSON dictionary
    """
    components = []

    for pkg in packages_list:
        component = {
            "type": pkg.get("type", "library"),
            "name": pkg["name"],
            "version": pkg["version"],
            "supplier": {
                "name": pkg.get("supplier", "Unknown"),
                "url": pkg.get("supplier_url", [])
            },
            "group": pkg.get("group", ""),
            "purl": pkg.get("purl", ""),
            "licenses": [
                {
                    "license": {
                        "name": pkg.get("license", "Unknown"),
                        "url": pkg.get("license_url", "")
                    }
                }
            ],
            "hashes": [
                {
                    "alg": "SHA-256",
                    "content": sha256_hash(f"{pkg['name']}@{pkg['version']}")
                }
            ]
        }
        components.append(component)

    sbom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.4",
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "tools": [
                {
                    "vendor": "SBOM Demo",
                    "name": "sbom-generator",
                    "version": "1.0.0"
                }
            ],
            "authors": [
                {
                    "name": "SBOM Demo",
                    "email": "demo@sbom.local"
                }
            ],
            "component": {
                "type": "application",
                "name": "Generated SBOM",
                "version": "1.0.0"
            }
        },
        "components": components
    }

    return sbom


def generate_sbom_from_requirements(requirements_txt_path: str) -> Dict:
    """
    Generate CycloneDX SBOM from a Python requirements.txt file.

    Args:
        requirements_txt_path: Path to requirements.txt

    Returns:
        Valid CycloneDX 1.4 JSON dictionary
    """
    packages = []

    try:
        with open(requirements_txt_path, 'r') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue

                # Parse package specification
                if '==' in line:
                    name, version = line.split('==')
                else:
                    name = line
                    version = "latest"

                packages.append({
                    "name": name.strip(),
                    "version": version.strip(),
                    "type": "library",
                    "supplier": "PyPI",
                    "group": "python",
                    "purl": f"pkg:pypi/{name}@{version}",
                    "license": "Unknown"
                })
    except FileNotFoundError:
        pass

    return generate_sbom_from_packages(packages)


def generate_demo_sbom() -> Dict:
    """
    Generate a realistic demo SBOM for a hypothetical "SecureApp v2.1"
    with real package information.

    Returns:
        Valid CycloneDX 1.4 JSON dictionary
    """
    packages = [
        {
            "name": "openssl",
            "version": "3.0.8",
            "type": "library",
            "supplier": "OpenSSL Project",
            "supplier_url": ["https://www.openssl.org/"],
            "group": "crypto",
            "purl": "pkg:generic/openssl@3.0.8",
            "license": "Apache-2.0",
            "license_url": "https://www.apache.org/licenses/LICENSE-2.0"
        },
        {
            "name": "log4j-core",
            "version": "2.17.1",
            "type": "library",
            "supplier": "Apache Foundation",
            "supplier_url": ["https://logging.apache.org/log4j/"],
            "group": "org.apache.logging.log4j",
            "purl": "pkg:maven/org.apache.logging.log4j/log4j-core@2.17.1",
            "license": "Apache-2.0",
            "license_url": "https://www.apache.org/licenses/LICENSE-2.0"
        },
        {
            "name": "spring-boot-starter-web",
            "version": "3.1.0",
            "type": "framework",
            "supplier": "Spring Community",
            "supplier_url": ["https://spring.io/"],
            "group": "org.springframework.boot",
            "purl": "pkg:maven/org.springframework.boot/spring-boot-starter-web@3.1.0",
            "license": "Apache-2.0",
            "license_url": "https://www.apache.org/licenses/LICENSE-2.0"
        },
        {
            "name": "jackson-databind",
            "version": "2.15.2",
            "type": "library",
            "supplier": "FasterXML",
            "supplier_url": ["https://github.com/FasterXML/jackson"],
            "group": "com.fasterxml.jackson.core",
            "purl": "pkg:maven/com.fasterxml.jackson.core/jackson-databind@2.15.2",
            "license": "Apache-2.0",
            "license_url": "https://www.apache.org/licenses/LICENSE-2.0"
        },
        {
            "name": "postgresql-jdbc",
            "version": "42.6.0",
            "type": "library",
            "supplier": "PostgreSQL Development Team",
            "supplier_url": ["https://jdbc.postgresql.org/"],
            "group": "org.postgresql",
            "purl": "pkg:maven/org.postgresql/postgresql@42.6.0",
            "license": "BSD-2-Clause",
            "license_url": "https://opensource.org/licenses/BSD-2-Clause"
        },
        {
            "name": "guava",
            "version": "32.1.2-jre",
            "type": "library",
            "supplier": "Google",
            "supplier_url": ["https://github.com/google/guava"],
            "group": "com.google.guava",
            "purl": "pkg:maven/com.google.guava/guava@32.1.2-jre",
            "license": "Apache-2.0",
            "license_url": "https://www.apache.org/licenses/LICENSE-2.0"
        }
    ]

    sbom = generate_sbom_from_packages(packages)

    # Set app-specific metadata
    sbom["metadata"]["component"]["name"] = "SecureApp"
    sbom["metadata"]["component"]["version"] = "2.1"
    sbom["metadata"]["authors"] = [
        {
            "name": "ACME Corporation",
            "email": "security@acme.local"
        }
    ]

    return sbom


def save_sbom(sbom: Dict, filepath: str) -> str:
    """
    Save SBOM to JSON file and return its hash.

    Args:
        sbom: CycloneDX dictionary
        filepath: Output filepath

    Returns:
        SHA-256 hash of the SBOM
    """
    os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)

    sbom_json = json.dumps(sbom, indent=2)
    with open(filepath, 'w') as f:
        f.write(sbom_json)

    sbom_hash = sha256_hash(sbom_json)
    return sbom_hash


def load_sbom(filepath: str) -> Dict:
    """Load SBOM from JSON file."""
    with open(filepath, 'r') as f:
        return json.load(f)


def get_sbom_hash(sbom: Dict) -> str:
    """Get SHA-256 hash of an SBOM."""
    sbom_json = json.dumps(sbom, sort_keys=True)
    return sha256_hash(sbom_json)


def extract_components(sbom: Dict) -> List[Dict]:
    """Extract component list from SBOM."""
    return sbom.get("components", [])


def validate_sbom(sbom: Dict) -> bool:
    """Validate SBOM structure."""
    required_fields = ["bomFormat", "specVersion", "components"]
    for field in required_fields:
        if field not in sbom:
            return False

    if sbom.get("bomFormat") != "CycloneDX":
        return False

    if sbom.get("specVersion") != "1.4":
        return False

    return True


if __name__ == "__main__":
    print("=" * 70)
    print("SBOM GENERATION DEMO")
    print("=" * 70)

    # Generate demo SBOM
    print("\n--- Generating Demo SBOM ---")
    sbom = generate_demo_sbom()

    print(f"Generated SBOM for: {sbom['metadata']['component']['name']} v{sbom['metadata']['component']['version']}")
    print(f"Number of components: {len(sbom['components'])}")

    # Validate SBOM
    print(f"SBOM valid: {validate_sbom(sbom)}")

    # Get hash
    sbom_hash = get_sbom_hash(sbom)
    print(f"SBOM Hash (SHA-256): {sbom_hash}")

    # Save and verify
    print("\n--- Saving SBOM ---")
    os.makedirs("data", exist_ok=True)
    saved_hash = save_sbom(sbom, "data/sbom.json")
    print(f"Saved to: data/sbom.json")
    print(f"Saved hash: {saved_hash}")

    # Display components
    print("\n--- Components ---")
    components = extract_components(sbom)
    for i, comp in enumerate(components, 1):
        print(f"{i}. {comp['name']} v{comp['version']}")
        print(f"   Type: {comp['type']}")
        print(f"   Supplier: {comp['supplier']['name']}")
        print(f"   License: {comp['licenses'][0]['license']['name']}")
        print(f"   PURL: {comp['purl']}")
        print()

    # Display full SBOM as JSON
    print("\n--- Full SBOM JSON ---")
    print(json.dumps(sbom, indent=2))
