"""
Web3 interaction layer for blockchain operations.

Handles all interactions with deployed smart contracts via Web3.py.
"""

import json
from typing import Tuple, Dict, Any, List
from web3 import Web3


class BlockchainService:
    """Service for interacting with deployed contracts."""

    def __init__(self, ganache_url: str, contracts_file: str):
        """
        Initialize the blockchain service.

        Args:
            ganache_url: URL to Ganache node (e.g., http://127.0.0.1:8545)
            contracts_file: Path to deployed_contracts.json with addresses and ABIs
        """
        self.w3 = Web3(Web3.HTTPProvider(ganache_url))

        if not self.w3.is_connected():
            raise ConnectionError(f"Could not connect to Ganache at {ganache_url}")

        with open(contracts_file, 'r') as f:
            contracts_data = json.load(f)

        self.contracts = {}
        for contract_name, contract_info in contracts_data.items():
            contract_address = Web3.to_checksum_address(contract_info['address'])
            contract_abi = contract_info['abi']
            self.contracts[contract_name] = self.w3.eth.contract(
                address=contract_address,
                abi=contract_abi
            )

    def get_accounts(self) -> List[str]:
        """
        Get list of available Ganache accounts.

        Returns:
            List of account addresses
        """
        return self.w3.eth.accounts

    def register_did(self, did: str, public_key: str, role: str, from_account: str) -> Dict[str, Any]:
        """
        Register a DID on-chain.

        Args:
            did: Decentralized Identifier
            public_key: Public key string
            role: Role (e.g., 'vendor', 'procurer')
            from_account: Ethereum account to send transaction from

        Returns:
            Dictionary with tx_hash and receipt
        """
        contract = self.contracts['DIDRegistry']
        tx_hash = contract.functions.registerDID(did, public_key, role).transact({
            'from': from_account,
            'gas': 300000
        })
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)

        return {
            'tx_hash': tx_hash.hex(),
            'block_number': receipt['blockNumber'],
            'gas_used': receipt['gasUsed'],
            'status': receipt['status']
        }

    def resolve_did(self, did: str) -> Dict[str, Any]:
        """
        Resolve a DID and return its document.

        Args:
            did: Decentralized Identifier

        Returns:
            Dictionary with DID document (exists, owner, publicKey, role, createdAt)
        """
        contract = self.contracts['DIDRegistry']
        result = contract.functions.resolveDID(did).call()

        return {
            'exists': result[0],
            'owner': result[1],
            'publicKey': result[2],
            'role': result[3],
            'createdAt': result[4]
        }

    def deactivate_did(self, did: str, from_account: str) -> Dict[str, Any]:
        """
        Deactivate a DID.

        Args:
            did: Decentralized Identifier
            from_account: Ethereum account (must be DID owner)

        Returns:
            Dictionary with tx_hash and receipt
        """
        contract = self.contracts['DIDRegistry']
        tx_hash = contract.functions.deactivateDID(did).transact({
            'from': from_account,
            'gas': 300000
        })
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)

        return {
            'tx_hash': tx_hash.hex(),
            'block_number': receipt['blockNumber'],
            'gas_used': receipt['gasUsed'],
            'status': receipt['status']
        }

    def issue_eligibility_vc(self, vc_id: str, issuer_did: str, subject_did: str,
                            standards: str, from_account: str) -> Dict[str, Any]:
        """
        Issue an Eligibility VC.

        Args:
            vc_id: Unique VC identifier
            issuer_did: DID of issuer
            subject_did: DID of subject
            standards: Standards claim (e.g., 'ISO27001')
            from_account: Ethereum account

        Returns:
            Dictionary with tx_hash and receipt
        """
        contract = self.contracts['EligibilityVCRegistry']
        tx_hash = contract.functions.issueVC(
            vc_id, issuer_did, subject_did, standards
        ).transact({
            'from': from_account,
            'gas': 300000
        })
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)

        return {
            'tx_hash': tx_hash.hex(),
            'block_number': receipt['blockNumber'],
            'gas_used': receipt['gasUsed'],
            'status': receipt['status']
        }

    def verify_eligibility_vc(self, vc_id: str) -> Dict[str, Any]:
        """
        Verify an Eligibility VC.

        Args:
            vc_id: VC identifier

        Returns:
            Dictionary with (exists, vc_data)
        """
        contract = self.contracts['EligibilityVCRegistry']
        exists, vc_data = contract.functions.verifyVC(vc_id).call()

        if exists:
            return {
                'exists': True,
                'vc': {
                    'id': vc_data[0],
                    'issuerDID': vc_data[1],
                    'subjectDID': vc_data[2],
                    'standards': vc_data[3],
                    'issuedAt': vc_data[4],
                    'valid': vc_data[5]
                }
            }
        else:
            return {'exists': False, 'vc': None}

    def issue_sbom_vc(self, vc_id: str, issuer_did: str, sbom_hash: str, merkle_root: str,
                     disclosure_type: str, zkp_pubkey: str, from_account: str) -> Dict[str, Any]:
        """
        Issue an SBOM VC.

        Args:
            vc_id: Unique VC identifier
            issuer_did: DID of issuer
            sbom_hash: SHA-256 hash of SBOM
            merkle_root: Merkle root of SBOM attributes
            disclosure_type: 'full', 'selective', or 'zkp'
            zkp_pubkey: ZKP public key (optional)
            from_account: Ethereum account

        Returns:
            Dictionary with tx_hash and receipt
        """
        contract = self.contracts['SBOMVCRegistry']
        tx_hash = contract.functions.issueVC(
            vc_id, issuer_did, sbom_hash, merkle_root, disclosure_type, zkp_pubkey
        ).transact({
            'from': from_account,
            'gas': 300000
        })
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)

        return {
            'tx_hash': tx_hash.hex(),
            'block_number': receipt['blockNumber'],
            'gas_used': receipt['gasUsed'],
            'status': receipt['status']
        }

    def verify_sbom_vc(self, vc_id: str) -> Dict[str, Any]:
        """
        Verify an SBOM VC.

        Args:
            vc_id: VC identifier

        Returns:
            Dictionary with (exists, vc_data)
        """
        contract = self.contracts['SBOMVCRegistry']
        exists, vc_data = contract.functions.verifyVC(vc_id).call()

        if exists:
            return {
                'exists': True,
                'vc': {
                    'id': vc_data[0],
                    'issuerDID': vc_data[1],
                    'sbomHash': vc_data[2],
                    'merkleRoot': vc_data[3],
                    'disclosureType': vc_data[4],
                    'zkpPublicKey': vc_data[5],
                    'issuedAt': vc_data[6],
                    'valid': vc_data[7]
                }
            }
        else:
            return {'exists': False, 'vc': None}

    def report_violation(self, reporter: str, vc_id: str, reason: str,
                        from_account: str) -> Dict[str, Any]:
        """
        Report a VC violation.

        Args:
            reporter: Reporter DID
            vc_id: VC ID being reported
            reason: Violation reason
            from_account: Ethereum account

        Returns:
            Dictionary with tx_hash and receipt
        """
        contract = self.contracts['PenaltyRegistry']
        tx_hash = contract.functions.reportViolation(
            reporter, vc_id, reason
        ).transact({
            'from': from_account,
            'gas': 300000
        })
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)

        return {
            'tx_hash': tx_hash.hex(),
            'block_number': receipt['blockNumber'],
            'gas_used': receipt['gasUsed'],
            'status': receipt['status']
        }

    def get_penalties(self, vc_id: str) -> Dict[str, Any]:
        """
        Get all penalties for a VC.

        Args:
            vc_id: VC identifier

        Returns:
            List of penalty records
        """
        contract = self.contracts['PenaltyRegistry']
        penalties = contract.functions.getPenalties(vc_id).call()

        return {
            'vc_id': vc_id,
            'penalties': [
                {
                    'reporter': p[0],
                    'vcId': p[1],
                    'reason': p[2],
                    'timestamp': p[3]
                }
                for p in penalties
            ]
        }

    def get_block_info(self, block_number: int) -> Dict[str, Any]:
        """
        Get block information.

        Args:
            block_number: Block number

        Returns:
            Block details
        """
        block = self.w3.eth.get_block(block_number)

        return {
            'number': block['number'],
            'timestamp': block['timestamp'],
            'miner': block['miner'],
            'gasUsed': block['gasUsed'],
            'gasLimit': block['gasLimit'],
            'transactionCount': len(block['transactions'])
        }

    def get_chain_info(self) -> Dict[str, Any]:
        """
        Get current blockchain state.

        Returns:
            Chain information (latest block, network id, etc.)
        """
        latest = self.w3.eth.block_number
        recent_blocks = []
        for i in range(max(0, latest - 4), latest + 1):
            try:
                block = self.w3.eth.get_block(i)
                recent_blocks.append({
                    'number': block['number'],
                    'hash': block['hash'].hex(),
                    'timestamp': block['timestamp'],
                    'tx_count': len(block['transactions'])
                })
            except Exception:
                pass
        recent_blocks.reverse()

        return {
            'latestBlockNumber': latest,
            'networkId': self.w3.net.version,
            'chainId': self.w3.eth.chain_id,
            'isConnected': self.w3.is_connected(),
            'recent_blocks': recent_blocks
        }

    def get_transaction_receipt(self, tx_hash: str) -> Dict[str, Any]:
        """
        Get transaction receipt details.

        Args:
            tx_hash: Transaction hash

        Returns:
            Receipt details
        """
        try:
            receipt = self.w3.eth.get_transaction_receipt(tx_hash)
            return {
                'txHash': receipt['transactionHash'].hex(),
                'blockNumber': receipt['blockNumber'],
                'gasUsed': receipt['gasUsed'],
                'status': receipt['status'],
                'contractAddress': receipt['contractAddress'],
                'from': receipt['from'],
                'to': receipt['to']
            }
        except Exception as e:
            return {'error': str(e)}
