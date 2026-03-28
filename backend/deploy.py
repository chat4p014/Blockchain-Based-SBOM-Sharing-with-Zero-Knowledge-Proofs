"""
Solidity contract deployment script.

Compiles and deploys all smart contracts to Ganache.
Saves deployed addresses and ABIs to deployed_contracts.json.

Supports two compilation methods:
  1. System solc (for ARM Linux, Mac, etc.) -- uses `solc` from PATH
  2. py-solc-x (for x86_64) -- downloads solc binary automatically

If py-solc-x fails (e.g. on ARM), install solc via your package manager:
  sudo add-apt-repository ppa:ethereum/ethereum
  sudo apt install solc
"""

import json
import os
import subprocess
import shutil
from pathlib import Path
from web3 import Web3


def compile_with_system_solc(contract_files):
    """Compile contracts using system-installed solc binary."""
    solc_path = shutil.which("solc")
    if not solc_path:
        return None

    print(f"Using system solc: {solc_path}")
    version_output = subprocess.check_output([solc_path, "--version"], text=True)
    print(f"  {version_output.strip().splitlines()[-1]}")

    compiled = {}
    for contract_name, contract_path in contract_files.items():
        result = subprocess.run(
            [solc_path, "--combined-json", "abi,bin", str(contract_path)],
            capture_output=True, text=True
        )
        if result.returncode != 0:
            print(f"ERROR compiling {contract_name}: {result.stderr}")
            return None

        output = json.loads(result.stdout)
        for key, data in output["contracts"].items():
            compiled[key] = {
                "abi": json.loads(data["abi"]) if isinstance(data["abi"], str) else data["abi"],
                "bin": data["bin"]
            }
    return compiled


def compile_with_solcx(contract_files):
    """Compile contracts using py-solc-x (downloads solc binary)."""
    try:
        from solcx import compile_files as solcx_compile, install_solc, get_installed_solc_versions
    except ImportError:
        print("py-solc-x not installed, skipping...")
        return None

    try:
        if "0.8.2" not in [str(v) for v in get_installed_solc_versions()]:
            print("Installing Solidity compiler 0.8.2 via py-solc-x...")
            install_solc("0.8.2")

        compiled = solcx_compile(
            [str(path) for path in contract_files.values()],
            output_values=['abi', 'bin'],
            solc_version='0.8.2'
        )
        return compiled
    except Exception as e:
        print(f"py-solc-x failed: {e}")
        return None


def deploy_contracts():
    """
    Compile and deploy all Solidity contracts.
    """

    # Connect to Ganache
    ganache_url = "http://127.0.0.1:8545"
    w3 = Web3(Web3.HTTPProvider(ganache_url))

    if not w3.is_connected():
        print(f"ERROR: Could not connect to Ganache at {ganache_url}")
        print("Make sure Ganache is running on port 8545")
        return False

    print(f"Connected to Ganache at {ganache_url}")
    accounts = w3.eth.accounts
    print(f"Available accounts: {len(accounts)}")
    deployer = accounts[0]
    print(f"Deployer account: {deployer}")

    # Get contract files
    contracts_dir = Path(__file__).parent.parent / "contracts"
    print(f"\nContract directory: {contracts_dir}")

    contract_files = {
        'DIDRegistry': contracts_dir / 'DIDRegistry.sol',
        'EligibilityVCRegistry': contracts_dir / 'EligibilityVCRegistry.sol',
        'SBOMVCRegistry': contracts_dir / 'SBOMVCRegistry.sol',
        'PenaltyRegistry': contracts_dir / 'PenaltyRegistry.sol',
    }

    # Check that all contract files exist
    for name, path in contract_files.items():
        if not path.exists():
            print(f"ERROR: Contract file not found: {path}")
            return False

    print("\nCompiling contracts...")

    # Try system solc first (works on ARM), then fall back to py-solc-x
    compiled = compile_with_system_solc(contract_files)
    if compiled is None:
        print("System solc not found, trying py-solc-x...")
        compiled = compile_with_solcx(contract_files)

    if compiled is None:
        print("\nERROR: Could not compile contracts.")
        print("Install solc on your system:")
        print("  Ubuntu/Debian: sudo add-apt-repository ppa:ethereum/ethereum && sudo apt install solc")
        print("  macOS: brew install solidity")
        print("  Snap: sudo snap install solc")
        return False

    print("Contracts compiled successfully")

    # Deploy contracts
    deployed_info = {}

    for contract_name, contract_path in contract_files.items():
        print(f"\nDeploying {contract_name}...")

        # Get compiled contract -- try exact key first, then search by contract name
        contract_key = f"{contract_path}:{contract_name}"
        contract_data = compiled.get(contract_key)
        if contract_data is None:
            # solc may use a different path format; search for matching contract name
            for key in compiled:
                if key.endswith(f":{contract_name}"):
                    contract_data = compiled[key]
                    break
        if contract_data is None:
            print(f"ERROR: Could not find compiled contract {contract_name}")
            print(f"  Available keys: {list(compiled.keys())}")
            return False
        abi = contract_data['abi']
        bytecode = contract_data['bin']

        # Create contract factory
        Contract = w3.eth.contract(abi=abi, bytecode=bytecode)

        # Deploy
        tx_hash = Contract.constructor().transact({'from': deployer, 'gas': 5000000})
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

        contract_address = receipt['contractAddress']
        print(f"  Deployed at: {contract_address}")
        print(f"  Tx hash: {tx_hash.hex()}")
        print(f"  Gas used: {receipt['gasUsed']}")

        deployed_info[contract_name] = {
            'address': contract_address,
            'abi': abi,
            'bytecode': bytecode,
            'txHash': tx_hash.hex(),
            'blockNumber': receipt['blockNumber']
        }

    # Save deployment info
    data_dir = Path(__file__).parent.parent / "data"
    data_dir.mkdir(exist_ok=True)

    output_file = data_dir / "deployed_contracts.json"
    with open(output_file, 'w') as f:
        json.dump(deployed_info, f, indent=2)

    print(f"\nDeployment complete!")
    print(f"Saved to: {output_file}")

    # Print summary
    print("\n" + "="*70)
    print("DEPLOYMENT SUMMARY")
    print("="*70)
    for contract_name, info in deployed_info.items():
        print(f"{contract_name}: {info['address']}")
    print("="*70)

    return True


if __name__ == '__main__':
    success = deploy_contracts()
    exit(0 if success else 1)
