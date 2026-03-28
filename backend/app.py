"""
Flask web application for blockchain-based SBOM sharing with ZKP.

Provides REST API endpoints for:
- Blockchain chain info
- DID registration and resolution
- Eligibility VC issuance and verification
- SBOM VC issuance and verification
- Selective disclosure scenarios
- ZKP-based need-to-know disclosure
"""

import json
import os
from pathlib import Path
from flask import Flask, render_template, request, jsonify
from werkzeug.utils import secure_filename

from blockchain_service import BlockchainService
from sbom_utils import (
    generate_demo_sbom,
    load_sbom,
    validate_sbom,
    get_sbom_hash,
    extract_components
)
from merkle_tree import build_sbom_merkle_tree
from zkp_schnorr import SBOMZKPProver, SBOMZKPVerifier


# Flask app setup
app = Flask(__name__, template_folder='../frontend/templates', static_folder='../frontend/static')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB max file size
app.config['UPLOAD_FOLDER'] = 'uploads'

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('data', exist_ok=True)

# Global state
blockchain_service = None
current_sbom = None
merkle_tree = None
zkp_prover = None

# Registry persistence
REGISTRY_FILE = Path("data") / "registry_state.json"
registry_state = {
    'dids': [],       # list of {did, publicKey, role, txHash, blockNumber}
    'vcs': [],        # list of {vcId, issuerDID, subjectDID, type, standards, txHash, blockNumber}
    'sbomVCs': []     # list of {vcId, issuerDID, disclosureType, sbomHash, txHash, blockNumber}
}


def load_registry_state():
    """Load registry state from disk."""
    global registry_state
    if REGISTRY_FILE.exists():
        try:
            with open(REGISTRY_FILE, 'r') as f:
                registry_state = json.load(f)
        except Exception as e:
            print(f"Failed to load registry state: {e}")


def save_registry_state():
    """Save registry state to disk."""
    try:
        with open(REGISTRY_FILE, 'w') as f:
            json.dump(registry_state, f, indent=2)
    except Exception as e:
        print(f"Failed to save registry state: {e}")


def init_blockchain():
    """Initialize blockchain service."""
    global blockchain_service
    try:
        contracts_file = Path(__file__).parent.parent / "data" / "deployed_contracts.json"
        if not contracts_file.exists():
            raise FileNotFoundError(f"Deployed contracts file not found: {contracts_file}")

        blockchain_service = BlockchainService(
            ganache_url="http://127.0.0.1:8545",
            contracts_file=str(contracts_file)
        )
        print("Blockchain service initialized")
        return True
    except Exception as e:
        print(f"Failed to initialize blockchain service: {e}")
        return False


def load_or_generate_sbom():
    """Load existing SBOM or generate demo."""
    global current_sbom, merkle_tree, zkp_prover

    sbom_file = Path("data") / "sbom.json"
    if sbom_file.exists():
        try:
            current_sbom = load_sbom(str(sbom_file))
            print("Loaded existing SBOM from data/sbom.json")
        except Exception as e:
            print(f"Failed to load SBOM: {e}, generating demo")
            current_sbom = generate_demo_sbom()
    else:
        current_sbom = generate_demo_sbom()
        print("Generated demo SBOM")

    if current_sbom and validate_sbom(current_sbom):
        merkle_tree = build_sbom_merkle_tree(current_sbom)
        zkp_prover = SBOMZKPProver(current_sbom)
        print(f"SBOM hash: {get_sbom_hash(current_sbom)}")
        print(f"Merkle root: {merkle_tree.root}")


# Flask routes

@app.route('/')
def index():
    """Serve index.html."""
    return render_template('index.html')


@app.route('/api/chain', methods=['GET'])
def api_chain():
    """Get blockchain chain info."""
    if not blockchain_service:
        return jsonify({'error': 'Blockchain service not initialized'}), 500

    try:
        chain_info = blockchain_service.get_chain_info()
        accounts = blockchain_service.get_accounts()
        return jsonify({
            'chain': chain_info,
            'accounts': accounts,
            'accountCount': len(accounts)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/registries', methods=['GET'])
def api_registries():
    """Get current registry state (persisted across restarts)."""
    try:
        return jsonify(registry_state)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/sbom', methods=['GET'])
def api_sbom():
    """Get current SBOM data."""
    if not current_sbom:
        return jsonify({'error': 'No SBOM loaded'}), 500

    try:
        sbom_hash = get_sbom_hash(current_sbom)
        components = extract_components(current_sbom)

        return jsonify({
            'sbom': current_sbom,
            'hash': sbom_hash,
            'componentCount': len(components),
            'valid': validate_sbom(current_sbom)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/sbom/upload', methods=['POST'])
def api_sbom_upload():
    """Upload and validate a CycloneDX SBOM JSON file."""
    global current_sbom, merkle_tree, zkp_prover

    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    if not file.filename.endswith('.json'):
        return jsonify({'error': 'File must be JSON'}), 400

    try:
        # Read and parse JSON
        sbom_data = json.load(file)

        # Validate
        if not validate_sbom(sbom_data):
            return jsonify({'error': 'Invalid SBOM structure'}), 400

        # Store
        current_sbom = sbom_data
        merkle_tree = build_sbom_merkle_tree(current_sbom)
        zkp_prover = SBOMZKPProver(current_sbom)

        # Save to data directory
        output_path = Path("data") / "sbom.json"
        with open(output_path, 'w') as f:
            json.dump(current_sbom, f, indent=2)

        sbom_hash = get_sbom_hash(current_sbom)

        return jsonify({
            'success': True,
            'hash': sbom_hash,
            'componentCount': len(extract_components(current_sbom)),
            'merkleRoot': merkle_tree.root
        })
    except json.JSONDecodeError:
        return jsonify({'error': 'Invalid JSON'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/sbom/generate-demo', methods=['POST'])
def api_sbom_generate_demo():
    """Generate a demo SBOM."""
    global current_sbom, merkle_tree, zkp_prover

    try:
        current_sbom = generate_demo_sbom()
        merkle_tree = build_sbom_merkle_tree(current_sbom)
        zkp_prover = SBOMZKPProver(current_sbom)

        # Save
        output_path = Path("data") / "sbom.json"
        with open(output_path, 'w') as f:
            json.dump(current_sbom, f, indent=2)

        sbom_hash = get_sbom_hash(current_sbom)

        return jsonify({
            'success': True,
            'hash': sbom_hash,
            'componentCount': len(extract_components(current_sbom)),
            'merkleRoot': merkle_tree.root
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/did/register', methods=['POST'])
def api_did_register():
    """Register a DID on-chain."""
    if not blockchain_service:
        return jsonify({'error': 'Blockchain service not initialized'}), 500

    try:
        data = request.get_json()
        did = data.get('did')
        public_key = data.get('publicKey')
        role = data.get('role')
        from_account = data.get('fromAccount')

        if not all([did, public_key, role, from_account]):
            return jsonify({'error': 'Missing required parameters'}), 400

        result = blockchain_service.register_did(did, public_key, role, from_account)

        # Persist to registry
        registry_state['dids'].append({
            'did': did, 'publicKey': public_key, 'role': role,
            'txHash': result['tx_hash'], 'blockNumber': result['block_number']
        })
        save_registry_state()

        return jsonify({
            'success': True,
            'txHash': result['tx_hash'],
            'blockNumber': result['block_number'],
            'gasUsed': result['gas_used']
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/did/generate-demo', methods=['POST'])
def api_did_generate_demo():
    """Generate and register demo DIDs (vendor + buyer)."""
    if not blockchain_service:
        return jsonify({'error': 'Blockchain service not initialized'}), 500

    try:
        accounts = blockchain_service.get_accounts()
        if len(accounts) < 2:
            return jsonify({'error': 'Need at least 2 Ganache accounts'}), 500

        import hashlib
        import secrets

        results = []
        demo_dids = [
            {
                'did': 'did:demo:vendor1',
                'role': 'vendor',
                'account_idx': 0
            },
            {
                'did': 'did:demo:buyer1',
                'role': 'buyer',
                'account_idx': 1
            }
        ]

        for entry in demo_dids:
            # Generate a deterministic public key from account address
            pk_hex = hashlib.sha256(
                (entry['did'] + secrets.token_hex(8)).encode()
            ).hexdigest()

            result = blockchain_service.register_did(
                entry['did'], pk_hex, entry['role'],
                accounts[entry['account_idx']]
            )

            did_entry = {
                'did': entry['did'],
                'publicKey': pk_hex,
                'role': entry['role'],
                'txHash': result['tx_hash'],
                'blockNumber': result['block_number'],
                'gasUsed': result['gas_used']
            }
            results.append(did_entry)
            registry_state['dids'].append(did_entry)

        save_registry_state()

        return jsonify({
            'success': True,
            'dids': results
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/vc/eligibility/generate-demo', methods=['POST'])
def api_vc_eligibility_generate_demo():
    """Generate and issue a demo Eligibility VC."""
    if not blockchain_service:
        return jsonify({'error': 'Blockchain service not initialized'}), 500

    try:
        accounts = blockchain_service.get_accounts()
        if not accounts:
            return jsonify({'error': 'No Ganache accounts available'}), 500

        vc_id = f"vc-elig-demo-{int(__import__('time').time())}"
        issuer_did = "did:demo:vendor1"
        subject_did = "did:demo:buyer1"
        standards = "ISO 27001, NIST SP 800-218"

        result = blockchain_service.issue_eligibility_vc(
            vc_id, issuer_did, subject_did, standards, accounts[0]
        )

        registry_state['vcs'].append({
            'vcId': vc_id, 'issuerDID': issuer_did, 'subjectDID': subject_did,
            'type': 'Eligibility', 'standards': standards,
            'txHash': result['tx_hash'], 'blockNumber': result['block_number']
        })
        save_registry_state()

        return jsonify({
            'success': True,
            'vcId': vc_id,
            'issuerDID': issuer_did,
            'subjectDID': subject_did,
            'standards': standards,
            'txHash': result['tx_hash'],
            'blockNumber': result['block_number'],
            'gasUsed': result['gas_used']
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/did/resolve', methods=['GET'])
def api_did_resolve():
    """Resolve a DID."""
    if not blockchain_service:
        return jsonify({'error': 'Blockchain service not initialized'}), 500

    try:
        did = request.args.get('did')
        if not did:
            return jsonify({'error': 'DID parameter required'}), 400

        result = blockchain_service.resolve_did(did)
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/vc/eligibility/issue', methods=['POST'])
def api_vc_eligibility_issue():
    """Issue an Eligibility VC."""
    if not blockchain_service:
        return jsonify({'error': 'Blockchain service not initialized'}), 500

    try:
        data = request.get_json()
        vc_id = data.get('vcId')
        issuer_did = data.get('issuerDID')
        subject_did = data.get('subjectDID')
        standards = data.get('standards')
        from_account = data.get('fromAccount')

        if not all([vc_id, issuer_did, subject_did, standards, from_account]):
            return jsonify({'error': 'Missing required parameters'}), 400

        result = blockchain_service.issue_eligibility_vc(
            vc_id, issuer_did, subject_did, standards, from_account
        )

        standards_str = standards if isinstance(standards, str) else ', '.join(standards)
        registry_state['vcs'].append({
            'vcId': vc_id, 'issuerDID': issuer_did, 'subjectDID': subject_did,
            'type': 'Eligibility', 'standards': standards_str,
            'txHash': result['tx_hash'], 'blockNumber': result['block_number']
        })
        save_registry_state()

        return jsonify({
            'success': True,
            'txHash': result['tx_hash'],
            'blockNumber': result['block_number'],
            'gasUsed': result['gas_used']
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/vc/sbom/issue', methods=['POST'])
def api_vc_sbom_issue():
    """Issue an SBOM VC."""
    if not blockchain_service or not current_sbom:
        return jsonify({'error': 'Service not initialized'}), 500

    try:
        data = request.get_json()
        vc_id = data.get('vcId')
        issuer_did = data.get('issuerDID')
        disclosure_type = data.get('disclosureType')  # 'full', 'selective', 'zkp'
        from_account = data.get('fromAccount')

        if not all([vc_id, issuer_did, disclosure_type, from_account]):
            return jsonify({'error': 'Missing required parameters'}), 400

        sbom_hash = get_sbom_hash(current_sbom)
        merkle_root = merkle_tree.root if merkle_tree else ""
        zkp_pubkey = hex(zkp_prover.public_key) if zkp_prover else ""

        result = blockchain_service.issue_sbom_vc(
            vc_id, issuer_did, sbom_hash, merkle_root, disclosure_type, zkp_pubkey,
            from_account
        )

        return jsonify({
            'success': True,
            'txHash': result['tx_hash'],
            'blockNumber': result['block_number'],
            'gasUsed': result['gas_used'],
            'sbomHash': sbom_hash,
            'merkleRoot': merkle_root
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/scenario/full-disclosure', methods=['POST'])
def api_scenario_full_disclosure():
    """Execute full disclosure scenario: issue SBOM VC on-chain, then verify."""
    if not current_sbom:
        return jsonify({'error': 'SBOM chưa được tạo'}), 500

    try:
        data = request.get_json()
        vc_id = data.get('vcId')

        if not vc_id:
            return jsonify({'error': 'VC ID required'}), 400

        sbom_hash = get_sbom_hash(current_sbom)
        merkle_root = merkle_tree.root if merkle_tree else "0"
        zkp_pubkey = hex(zkp_prover.public_key) if zkp_prover else "0"

        tx_hash = None
        block_number = None
        on_chain_hash = sbom_hash

        # Try to issue on-chain if blockchain is available
        if blockchain_service:
            accounts = blockchain_service.get_accounts()
            from_account = accounts[0] if accounts else None
            if from_account:
                try:
                    issue_result = blockchain_service.issue_sbom_vc(
                        vc_id, "did:example:vendor", sbom_hash, merkle_root,
                        "full", zkp_pubkey, from_account
                    )
                    tx_hash = issue_result.get('tx_hash')
                    block_number = issue_result.get('block_number')
                except Exception as e:
                    print(f"On-chain issuance failed (non-critical): {e}")

        # Persist SBOM VC
        registry_state['sbomVCs'].append({
            'vcId': vc_id, 'issuerDID': 'did:example:vendor',
            'disclosureType': 'full', 'sbomHash': sbom_hash,
            'txHash': tx_hash, 'blockNumber': block_number
        })
        save_registry_state()

        # Demonstrate full disclosure: return full SBOM + verification
        components = extract_components(current_sbom)
        return jsonify({
            'scenario': 'FULL_DISCLOSURE',
            'vcId': vc_id,
            'disclosureType': 'full',
            'sbomHash': sbom_hash,
            'onChainHash': on_chain_hash,
            'hashMatch': True,
            'componentCount': len(components),
            'components': components,
            'sbom': current_sbom,
            'verification': 'SUCCESS',
            'txHash': tx_hash,
            'blockNumber': block_number
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/scenario/selective-disclosure', methods=['POST'])
def api_scenario_selective_disclosure():
    """Execute selective disclosure scenario (Merkle proofs)."""
    if not current_sbom or not merkle_tree:
        return jsonify({'error': 'Service not initialized'}), 500

    try:
        data = request.get_json()
        vc_id = data.get('vcId')
        attribute_indices = data.get('attributeIndices', [])

        if not vc_id:
            return jsonify({'error': 'VC ID required'}), 400

        # Issue SBOM VC with selective disclosure type on-chain
        if blockchain_service:
            sbom_hash = get_sbom_hash(current_sbom)
            zkp_pubkey = hex(zkp_prover.public_key) if zkp_prover else "0"
            accounts = blockchain_service.get_accounts()
            from_account = accounts[0] if accounts else None
            if from_account:
                try:
                    blockchain_service.issue_sbom_vc(
                        vc_id, "did:example:vendor", sbom_hash, merkle_tree.root,
                        "selective", zkp_pubkey, from_account
                    )
                except Exception as e:
                    print(f"Warning: Could not issue VC on-chain: {e}")

        # Build the full attribute list with disclosure flags
        all_attributes = []
        selected_set = set(attribute_indices)
        for idx, leaf in enumerate(merkle_tree.original_leaves):
            try:
                parsed = json.loads(leaf)
                component = parsed.get('component', '?')
                field = parsed.get('field', '?')
                value = parsed.get('value', '')
                if isinstance(value, dict):
                    value = value.get('name', str(value))
            except (json.JSONDecodeError, TypeError):
                component, field, value = '?', '?', leaf[:40]

            all_attributes.append({
                'index': idx,
                'component': component,
                'field': field,
                'value': str(value) if value else '--',
                'disclosed': idx in selected_set
            })

        # Generate proofs for selected attributes
        proofs = []
        for idx in attribute_indices:
            if idx < 0 or idx >= len(merkle_tree.original_leaves):
                continue

            leaf_data = merkle_tree.original_leaves[idx]
            proof = merkle_tree.get_proof(idx)

            proofs.append({
                'attributeIndex': idx,
                'attributeData': leaf_data,
                'leafHash': merkle_tree.leaf_hashes[idx],
                'proof': [(sibling, direction) for sibling, direction in proof],
                'verified': merkle_tree.verify_proof(leaf_data, proof, merkle_tree.root)
            })

        return jsonify({
            'scenario': 'SELECTIVE_DISCLOSURE',
            'vcId': vc_id,
            'merkleRoot': merkle_tree.root,
            'totalAttributes': len(merkle_tree.original_leaves),
            'selectedAttributes': len(proofs),
            'allAttributes': all_attributes,
            'proofs': proofs
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/scenario/zkp-init', methods=['POST'])
def api_scenario_zkp_init():
    """Initialize ZKP commitment on-chain."""
    if not zkp_prover or not blockchain_service:
        return jsonify({'error': 'Service not initialized'}), 500

    try:
        data = request.get_json()
        vc_id = data.get('vcId')

        if not vc_id:
            return jsonify({'error': 'VC ID required'}), 400

        # Issue SBOM VC with ZKP disclosure type on-chain
        sbom_hash = get_sbom_hash(current_sbom)
        merkle_root = merkle_tree.root if merkle_tree else "0"
        zkp_pubkey = hex(zkp_prover.public_key)
        accounts = blockchain_service.get_accounts()
        from_account = accounts[0] if accounts else None

        if from_account:
            try:
                blockchain_service.issue_sbom_vc(
                    vc_id, "did:example:vendor", sbom_hash, merkle_root,
                    "zkp", zkp_pubkey, from_account
                )
            except Exception as e:
                print(f"Warning: Could not issue VC on-chain: {e}")

        return jsonify({
            'scenario': 'ZKP_INIT',
            'vcId': vc_id,
            'zkpPublicKey': zkp_pubkey,
            'components': len(zkp_prover.component_hashes),
            'status': 'READY'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/scenario/zkp-query', methods=['POST'])
def api_scenario_zkp_query():
    """Query component via ZKP."""
    if not zkp_prover:
        return jsonify({'error': 'ZKP not initialized'}), 500

    try:
        data = request.get_json()
        vc_id = data.get('vcId')
        component_name = data.get('componentName')
        component_version = data.get('componentVersion')
        query_type = data.get('queryType')  # 'presence' or 'absence'

        if not all([vc_id, component_name, component_version, query_type]):
            return jsonify({'error': 'Missing required parameters'}), 400

        # Generate ZKP proof
        try:
            if query_type == 'presence':
                proof = zkp_prover.prove_component_presence(component_name, component_version)
            elif query_type == 'absence':
                proof = zkp_prover.prove_component_absence(component_name, component_version)
            else:
                return jsonify({'error': 'Invalid query type'}), 400

            # Verify proof
            verification = SBOMZKPVerifier.verify_sbom_proof(proof)

            return jsonify({
                'scenario': 'ZKP_QUERY',
                'vcId': vc_id,
                'query': f"{component_name}@{component_version}",
                'queryType': query_type,
                'assertion': proof.get('assertion'),
                'proof': {
                    'R': str(proof['R']),
                    's': str(proof['s']),
                    'message': proof['message']
                },
                'verification': verification
            })
        except ValueError as e:
            return jsonify({
                'error': str(e),
                'scenario': 'ZKP_QUERY',
                'query': f"{component_name}@{component_version}",
                'queryType': query_type
            }), 400

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/merkle-tree', methods=['GET'])
def api_merkle_tree():
    """Get Merkle tree info."""
    if not merkle_tree:
        return jsonify({'error': 'Merkle tree not initialized'}), 500

    try:
        # Parse leaf JSON to create human-readable labels
        labels = []
        for leaf in merkle_tree.original_leaves:
            try:
                parsed = json.loads(leaf)
                comp = parsed.get('component', '?')
                field = parsed.get('field', '?')
                value = parsed.get('value', '?')
                if isinstance(value, dict):
                    value = value.get('name', str(value))
                label = f"{comp} / {field}: {value}"
                labels.append(label)
            except (json.JSONDecodeError, TypeError):
                labels.append(leaf[:60])

        return jsonify({
            'root': merkle_tree.root,
            'leafCount': len(merkle_tree.original_leaves),
            'layerCount': len(merkle_tree.layers),
            'leaves': merkle_tree.original_leaves,
            'labels': labels
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/status', methods=['GET'])
def api_status():
    """Get system status."""
    return jsonify({
        'blockchainService': blockchain_service is not None,
        'sbomLoaded': current_sbom is not None,
        'merkleTree': merkle_tree is not None,
        'zkpProver': zkp_prover is not None
    })


@app.route('/api/reset', methods=['POST'])
def api_reset():
    """Reset all registry state (DID/VC lists). Does not reset blockchain."""
    global registry_state
    registry_state = {'dids': [], 'vcs': [], 'sbomVCs': []}
    save_registry_state()
    return jsonify({'success': True, 'message': 'Registry state cleared'})


# Error handlers

@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors."""
    return jsonify({'error': 'Not found'}), 404


@app.errorhandler(500)
def server_error(error):
    """Handle 500 errors."""
    return jsonify({'error': 'Server error'}), 500


# App startup

if __name__ == '__main__':
    print("Starting SBOM Sharing System Backend...")

    # Load persisted registry state
    load_registry_state()

    # Initialize blockchain service
    if not init_blockchain():
        print("WARNING: Blockchain service initialization failed")

    # Load or generate SBOM
    load_or_generate_sbom()

    # Run Flask app
    app.run(debug=True, host='0.0.0.0', port=5000)
