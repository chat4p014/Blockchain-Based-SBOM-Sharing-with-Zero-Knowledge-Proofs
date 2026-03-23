# Blockchain-Based SBOM Sharing with Zero-Knowledge Proofs

A proof-of-concept system for securely sharing Software Bills of Materials (SBOMs) on a local Ethereum blockchain, with three privacy-preserving disclosure methods. Built as a thesis mini project for the Vietnamese Academy of Cryptographic Technology, extending the architecture proposed by Xia et al. (2024).

## Overview

The system lets software vendors publish SBOMs on-chain and share them with procurers at different privacy levels:

1. **Full Disclosure** -- Complete SBOM shared; SHA-256 hash verified on-chain.
2. **Selective Disclosure** -- Only requested component attributes are revealed, verified via Merkle proofs.
3. **Zero-Knowledge Proofs** -- Vendor proves component presence/absence without revealing the SBOM, using the Schnorr protocol with Fiat-Shamir heuristic.

## Architecture

```
Frontend (Bootstrap 5)
        |
   HTTP/REST
        |
Flask API  (app.py, 20+ endpoints)
    |           |            |
BlockchainService   MerkleTree   SchnorrZKP
    |
 Web3.py
    |
 Ganache
    |
 Smart Contracts
   |- DIDRegistry
   |- EligibilityVCRegistry
   |- SBOMVCRegistry
   |- PenaltyRegistry
```

## Tech Stack

| Layer | Technology |
|---|---|
| Blockchain | Ganache (local Ethereum) |
| Smart Contracts | Solidity 0.8.2 |
| Backend | Python 3, Flask 3.0, Web3.py |
| Frontend | HTML5, Bootstrap 5, vanilla JS |
| SBOM Format | CycloneDX 1.4 JSON |
| Selective Disclosure | Merkle tree (SHA-256) |
| ZKP | Schnorr NIZK + Fiat-Shamir |

## Prerequisites

- Python 3.8+
- Node.js 16+ (for Ganache)
- Docker & Docker Compose (for Blockscout explorer, optional)

## Setup

### 1. Install Ganache

**Option A -- GUI:** Download from https://archive.trufflesuite.com/ganache/, open it, and click "Quickstart Ethereum" (default port 8545).

**Option B -- CLI:**

```bash
npm install -g ganache
ganache --port 8545 --deterministic
```

### 2. Install Python dependencies

```bash
cd project/demo_v2
pip install -r requirements.txt
```

### 3. Deploy smart contracts

```bash
cd backend
python deploy.py
```

Compiles and deploys 4 contracts to Ganache. Output saved to `data/deployed_contracts.json`.

On first run, `py-solc-x` will download the Solidity 0.8.2 compiler (requires internet).

### 4. Start the application

```bash
python app.py
```

Open http://localhost:5000 in a browser.

### 5. Blockscout Explorer (optional)

Blockscout provides a web-based blockchain explorer for browsing blocks, transactions, and deployed contracts on Ganache.

**Quick start:**

```bash
cd devops
./setup-blockscout.sh
```

Once running:
- Explorer UI: http://localhost:3000
- Backend API: http://localhost:4000/api/v2

**Management commands:**

| Command | Description |
|---|---|
| `./setup-blockscout.sh` | Start Blockscout (checks Docker + Ganache first) |
| `./setup-blockscout.sh stop` | Stop all containers |
| `./setup-blockscout.sh reset` | Destroy data and restart fresh |
| `./setup-blockscout.sh logs` | Tail backend logs |
| `./setup-blockscout.sh status` | Show running containers |

**Remote / tunnel access:** If accessing Blockscout through a reverse proxy or Cloudflare Tunnel, update the `NEXT_PUBLIC_APP_HOST`, `NEXT_PUBLIC_API_HOST`, and protocol/port variables in `devops/docker-compose.yml` to match your public domain.

## Quick Demo

1. **Tab "SBOM"** -- Click "Tao SBOM demo" to generate a sample SBOM with 6 components.
2. **Tab "Dang ky (DID/VC)"** -- Click "Tao DID demo" to register vendor + buyer DIDs on-chain, then "Tao VC demo" to issue an Eligibility VC.
3. **Tab "Kich ban 1"** -- Full Disclosure: issues an SBOM VC and verifies the hash on-chain.
4. **Tab "Kich ban 2"** -- Selective Disclosure: select attributes, verify with Merkle proofs.
5. **Tab "Kich ban 3"** -- ZKP: initialize, then query for component presence/absence.

## API Reference

### System

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/status` | System status |
| GET | `/api/chain` | Blockchain info and accounts |
| GET | `/api/registries` | Registry summary |

### SBOM

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/sbom` | Current SBOM data |
| POST | `/api/sbom/generate-demo` | Generate demo SBOM (6 components) |
| POST | `/api/sbom/upload` | Upload a CycloneDX JSON file |
| GET | `/api/merkle-tree` | Merkle tree info |

### DIDs

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/did/register` | Register a DID manually |
| POST | `/api/did/generate-demo` | Auto-register vendor + buyer DIDs |
| GET | `/api/did/resolve?did=...` | Resolve a DID |

### Verifiable Credentials

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/vc/eligibility/issue` | Issue Eligibility VC manually |
| POST | `/api/vc/eligibility/generate-demo` | Auto-issue demo Eligibility VC |
| POST | `/api/vc/sbom/issue` | Issue SBOM VC |

### Disclosure Scenarios

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/scenario/full-disclosure` | Full SBOM disclosure |
| POST | `/api/scenario/selective-disclosure` | Merkle proof disclosure |
| POST | `/api/scenario/zkp-init` | Initialize ZKP session |
| POST | `/api/scenario/zkp-query` | Query component via ZKP |


## Project Structure

```
.
  contracts/
    DIDRegistry.sol             -- DID management
    EligibilityVCRegistry.sol   -- Eligibility VC issuance
    SBOMVCRegistry.sol          -- SBOM VC with hash + Merkle root
    PenaltyRegistry.sol         -- Violation tracking
  backend/
    deploy.py                   -- Compile + deploy contracts
    blockchain_service.py       -- Web3.py integration layer
    app.py                      -- Flask REST API
    sbom_utils.py               -- SBOM generation/validation (CycloneDX 1.4)
    merkle_tree.py              -- Merkle tree for selective disclosure
    zkp_schnorr.py              -- Schnorr ZKP implementation
  frontend/
    templates/index.html        -- Bootstrap 5 UI (5 tabs)
    static/style.css            -- Dark theme
    static/app.js               -- Frontend logic
  devops/
    docker-compose.yml          -- Blockscout + PostgreSQL stack
    setup-blockscout.sh         -- Bootstrap script for Blockscout
  data/                         -- Generated at runtime
  requirements.txt
```

## Smart Contracts

| Contract | Purpose | Key Functions |
|---|---|---|
| DIDRegistry | Manage decentralized identifiers | registerDID, resolveDID, deactivateDID |
| EligibilityVCRegistry | Issue compliance credentials | issueVC, verifyVC, revokeVC |
| SBOMVCRegistry | Issue SBOM credentials with crypto commitments | issueVC, verifyVC, getSBOMHash, getMerkleRoot |
| PenaltyRegistry | Track fraudulent VC claims | reportViolation, getPenalties |


## Note

This is a simple educational demonstration system.
