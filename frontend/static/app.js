// SBOM Blockchain Demo Frontend
// Vanilla JavaScript, Bootstrap 5, Fetch API

// ============================================================================
// Global State
// ============================================================================

let currentSBOM = null;
let chainInfo = null;
let accounts = [];
let merkleTree = null;
let registeredDIDs = new Map();
let issuedVCs = [];

// ============================================================================
// Utility Functions
// ============================================================================

function formatHash(hash) {
    if (!hash || hash === '--') return hash;
    return hash;
}

function formatHashShort(hash) {
    if (!hash || hash === '--') return hash;
    if (hash.length <= 16) return hash;
    return hash.substring(0, 10) + '...' + hash.slice(-6);
}

function formatTimestamp(timestamp) {
    if (!timestamp) return '--';
    try {
        // Ganache returns Unix seconds; JS Date needs milliseconds
        let date;
        if (typeof timestamp === 'number') {
            date = new Date(timestamp < 1e12 ? timestamp * 1000 : timestamp);
        } else {
            date = new Date(timestamp);
        }
        if (isNaN(date.getTime())) return '--';
        return date.toLocaleString('vi-VN');
    } catch {
        return String(timestamp);
    }
}

async function apiFetch(endpoint, options = {}) {
    const defaultOptions = {
        headers: {
            'Content-Type': 'application/json',
        },
    };

    const response = await fetch(endpoint, {
        ...defaultOptions,
        ...options,
    });

    if (!response.ok) {
        let errorMsg = 'API error';
        try {
            const errorData = await response.json();
            errorMsg = errorData.error || errorMsg;
        } catch {}
        throw new Error(errorMsg);
    }

    return await response.json();
}

function showError(message, containerId) {
    const container = document.getElementById(containerId);
    if (!container) return;

    const alertDiv = document.createElement('div');
    alertDiv.className = 'alert alert-danger';
    alertDiv.textContent = 'Lỗi: ' + message;
    container.innerHTML = '';
    container.appendChild(alertDiv);
    container.style.display = 'block';
}

function showSuccess(message, containerId) {
    const container = document.getElementById(containerId);
    if (!container) return;

    const alertDiv = document.createElement('div');
    alertDiv.className = 'alert alert-success';
    alertDiv.textContent = 'Thành công: ' + message;
    container.innerHTML = '';
    container.appendChild(alertDiv);
    container.style.display = 'block';
}

function disableButton(btnId, disabled = true) {
    const btn = document.getElementById(btnId);
    if (btn) {
        btn.disabled = disabled;
    }
}

// ============================================================================
// Blockchain Info (Sidebar)
// ============================================================================

async function loadChainInfo() {
    try {
        const data = await apiFetch('/api/chain');
        chainInfo = data;
        accounts = data.accounts || [];

        // Update sidebar
        const networkId = data.chain?.networkId || data.chain?.network_id || '--';
        const blockNumber = data.chain?.latestBlockNumber || data.chain?.current_block_number || '--';

        document.getElementById('networkId').textContent = networkId;
        document.getElementById('currentBlock').textContent = blockNumber;
        document.getElementById('accountCount').textContent = data.accountCount + ' tài khoản';

        // Update badge
        document.getElementById('chainInfoBadge').textContent =
            `Network: ${networkId} | Block: ${blockNumber}`;

        // Load recent blocks
        loadRecentBlocks(data.chain);

        // Load account dropdowns in modals
        loadAccountDropdowns();
    } catch (error) {
        console.error('Error loading chain info:', error);
        document.getElementById('chainInfoBadge').textContent = 'Network: Lỗi kết nối';
    }
}

function loadRecentBlocks(chainData) {
    const listDiv = document.getElementById('recentBlocksList');
    if (!chainData?.recent_blocks || chainData.recent_blocks.length === 0) {
        listDiv.innerHTML = '<small class="text-muted">Không có khối gần đây</small>';
        return;
    }

    let html = '';
    chainData.recent_blocks.slice(0, 5).forEach((block) => {
        html += `
            <div class="mb-2 p-2" style="background-color: rgba(255,255,255,0.05); border-radius: 4px;">
                <div class="d-flex justify-content-between align-items-center mb-1">
                    <small class="fw-bold">Block ${block.number || block.block_number}</small>
                    <small class="text-muted">${block.tx_count || 0} tx</small>
                </div>
                <small class="monospace text-sm d-block" style="word-break:break-all;">${block.hash}</small>
                <small class="text-muted d-block">${formatTimestamp(block.timestamp)}</small>
            </div>
        `;
    });

    listDiv.innerHTML = html;
}

function loadAccountDropdowns() {
    const dropdowns = [document.getElementById('modalFromAccount'), document.getElementById('modalVCFromAccount')];

    dropdowns.forEach((dropdown) => {
        if (!dropdown) return;
        dropdown.innerHTML = '';
        accounts.forEach((account, idx) => {
            const option = document.createElement('option');
            option.value = account;
            option.textContent = `Account ${idx}: ${formatHashShort(account)}`;
            dropdown.appendChild(option);
        });
    });
}

// ============================================================================
// SBOM Management (Tab 1)
// ============================================================================

async function loadSBOM() {
    try {
        const data = await apiFetch('/api/sbom');
        currentSBOM = data.sbom;

        // Show info panel
        document.getElementById('sbomInfo').style.display = 'block';
        document.getElementById('sbomNoData').style.display = 'none';

        // Display metadata
        document.getElementById('sbomFormat').textContent = data.sbom?.bomFormat || '--';
        document.getElementById('sbomSpecVersion').textContent = data.sbom?.specVersion || '--';
        document.getElementById('sbomTimestamp').textContent = formatTimestamp(data.sbom?.metadata?.timestamp);
        document.getElementById('sbomHash').textContent = data.hash || '--';

        // Display components
        const components = data.sbom?.components || [];
        let tableHtml = '';
        components.forEach((comp) => {
            const licenseList = comp.licenses || [];
            const licenseName = licenseList[0]?.license?.name || '--';
            tableHtml += `
                <tr>
                    <td>${comp.name}</td>
                    <td>${comp.version}</td>
                    <td>${comp.supplier?.name || '--'}</td>
                    <td>${licenseName}</td>
                    <td><small>${comp.purl || '--'}</small></td>
                </tr>
            `;
        });

        document.getElementById('sbomComponentsTable').innerHTML =
            tableHtml || '<tr><td colspan="5" class="text-muted">Không có thành phần</td></tr>';

        // Load merkle tree info and refresh selective disclosure attributes
        await loadMerkleTree();
        await loadSelectiveDisclosureAttributes();
    } catch (error) {
        console.error('Error loading SBOM:', error);
        document.getElementById('sbomInfo').style.display = 'none';
        document.getElementById('sbomNoData').style.display = 'block';
    }
}

async function generateDemoSBOM() {
    disableButton('btnGenerateDemo', true);
    try {
        const data = await apiFetch('/api/sbom/generate-demo', {
            method: 'POST',
        });
        await loadSBOM();
    } catch (error) {
        document.getElementById('sbomNoData').style.display = 'block';
        document.getElementById('sbomNoData').textContent = 'Lỗi: ' + error.message;
        document.getElementById('sbomNoData').className = 'alert alert-danger';
    } finally {
        disableButton('btnGenerateDemo', false);
    }
}

function setupSBOMUpload() {
    const fileInput = document.getElementById('sbomFileInput');
    document.getElementById('btnUploadSBOM').addEventListener('click', () => {
        fileInput.click();
    });

    fileInput.addEventListener('change', async (e) => {
        const file = e.target.files[0];
        if (!file) return;

        const formData = new FormData();
        formData.append('file', file);

        disableButton('btnUploadSBOM', true);
        try {
            const data = await apiFetch('/api/sbom/upload', {
                method: 'POST',
                headers: {}, // Let browser set Content-Type with boundary
                body: formData,
            });
            await loadSBOM();
        } catch (error) {
            document.getElementById('sbomNoData').style.display = 'block';
            document.getElementById('sbomNoData').textContent = 'Lỗi: ' + error.message;
            document.getElementById('sbomNoData').className = 'alert alert-danger';
        } finally {
            disableButton('btnUploadSBOM', false);
            fileInput.value = '';
        }
    });
}

// ============================================================================
// Merkle Tree (used in Tab 2)
// ============================================================================

async function loadMerkleTree() {
    try {
        const data = await apiFetch('/api/merkle-tree');
        merkleTree = data;
    } catch (error) {
        console.error('Error loading merkle tree:', error);
    }
}

// ============================================================================
// DID/VC Registry (Tab 2)
// ============================================================================

function setupDIDRegistry() {
    document.getElementById('btnRegisterDID').addEventListener('click', () => {
        const modal = new bootstrap.Modal(document.getElementById('registerDIDModal'));
        modal.show();
    });

    document.getElementById('btnSubmitDID').addEventListener('click', async () => {
        const did = document.getElementById('modalDID').value.trim();
        const publicKey = document.getElementById('modalPublicKey').value.trim();
        const role = document.getElementById('modalRole').value;
        const fromAccount = document.getElementById('modalFromAccount').value;

        if (!did || !publicKey || !role) {
            alert('Vui lòng điền đầy đủ thông tin');
            return;
        }

        disableButton('btnSubmitDID', true);
        try {
            const result = await apiFetch('/api/did/register', {
                method: 'POST',
                body: JSON.stringify({
                    did,
                    publicKey,
                    role,
                    fromAccount,
                }),
            });

            // Store DID locally
            registeredDIDs.set(did, { role, active: true });

            // Update table
            updateDIDRegistry();

            // Show result
            const resultPanel = document.getElementById('registryResultPanel');
            resultPanel.innerHTML = `
                <div class="alert alert-success">
                    <strong>DID đăng ký thành công</strong><br>
                    <small>Tx Hash: <span class="monospace text-break">${result.txHash}</span></small><br>
                    <small>Block: ${result.blockNumber}</small><br>
                    <small>Gas: ${result.gasUsed}</small>
                </div>
            `;
            resultPanel.style.display = 'block';

            // Close modal
            const modal = bootstrap.Modal.getInstance(document.getElementById('registerDIDModal'));
            modal.hide();

            // Clear form
            document.getElementById('modalDID').value = '';
            document.getElementById('modalPublicKey').value = '';
        } catch (error) {
            showError(error.message, 'registryResultPanel');
        } finally {
            disableButton('btnSubmitDID', false);
        }
    });
}

function updateDIDRegistry() {
    const tableBody = document.getElementById('didRegistryTable');
    if (registeredDIDs.size === 0) {
        tableBody.innerHTML = '<tr><td colspan="4" class="text-muted">Chưa có DID nào được đăng ký</td></tr>';
        return;
    }

    let html = '';
    registeredDIDs.forEach((value, did) => {
        html += `
            <tr>
                <td><small>${did}</small></td>
                <td>${value.role}</td>
                <td><small class="monospace text-sm text-break">${value.publicKey || '0x...'}</small></td>
                <td><span class="status-badge status-success">Active</span></td>
            </tr>
        `;
    });
    tableBody.innerHTML = html;
}

function setupVCRegistry() {
    document.getElementById('btnIssueEligibilityVC').addEventListener('click', () => {
        const modal = new bootstrap.Modal(document.getElementById('issueVCModal'));
        modal.show();
    });

    document.getElementById('btnSubmitVC').addEventListener('click', async () => {
        const vcId = document.getElementById('modalVCID').value.trim();
        const issuerDID = document.getElementById('modalIssuerDID').value.trim();
        const subjectDID = document.getElementById('modalSubjectDID').value.trim();
        const standards = document.getElementById('modalStandards').value.trim();
        const fromAccount = document.getElementById('modalVCFromAccount').value;

        if (!vcId || !issuerDID || !subjectDID || !standards) {
            alert('Vui lòng điền đầy đủ thông tin');
            return;
        }

        disableButton('btnSubmitVC', true);
        try {
            const result = await apiFetch('/api/vc/eligibility/issue', {
                method: 'POST',
                body: JSON.stringify({
                    vcId,
                    issuerDID,
                    subjectDID,
                    standards: standards.split(',').map((s) => s.trim()),
                    fromAccount,
                }),
            });

            // Store VC locally
            issuedVCs.push({ vcId, issuerDID, subjectDID, type: 'Eligibility' });

            // Update table
            updateVCRegistry();

            // Show result
            const resultPanel = document.getElementById('registryResultPanel');
            resultPanel.innerHTML = `
                <div class="alert alert-success">
                    <strong>VC cấp thành công</strong><br>
                    <small>Tx Hash: <span class="monospace text-break">${result.txHash}</span></small><br>
                    <small>Block: ${result.blockNumber}</small><br>
                    <small>Gas: ${result.gasUsed}</small>
                </div>
            `;
            resultPanel.style.display = 'block';

            // Close modal
            const modal = bootstrap.Modal.getInstance(document.getElementById('issueVCModal'));
            modal.hide();

            // Clear form
            document.getElementById('modalVCID').value = '';
            document.getElementById('modalIssuerDID').value = '';
            document.getElementById('modalSubjectDID').value = '';
            document.getElementById('modalStandards').value = '';
        } catch (error) {
            showError(error.message, 'registryResultPanel');
        } finally {
            disableButton('btnSubmitVC', false);
        }
    });
}

function updateVCRegistry() {
    const tableBody = document.getElementById('vcRegistryTable');
    if (issuedVCs.length === 0) {
        tableBody.innerHTML = '<tr><td colspan="4" class="text-muted">Chưa có VC nào được cấp</td></tr>';
        return;
    }

    let html = '';
    issuedVCs.forEach((vc) => {
        html += `
            <tr>
                <td><small>${vc.vcId}</small></td>
                <td><small>${vc.issuerDID}</small></td>
                <td><small>${vc.subjectDID}</small></td>
                <td>${vc.type}</td>
            </tr>
        `;
    });
    tableBody.innerHTML = html;
}

// ============================================================================
// Demo Data Generation (DID + VC)
// ============================================================================

async function generateDemoDIDs() {
    disableButton('btnGenerateDemoDIDs', true);
    try {
        const result = await apiFetch('/api/did/generate-demo', {
            method: 'POST',
        });

        // Store DIDs locally
        result.dids.forEach((d) => {
            registeredDIDs.set(d.did, {
                role: d.role,
                publicKey: d.publicKey,
                active: true,
            });
        });

        updateDIDRegistry();

        const resultPanel = document.getElementById('registryResultPanel');
        let didsHtml = result.dids.map((d) =>
            `<small>${d.did} (${d.role}) - Tx: <span class="monospace text-break">${d.txHash}</span></small>`
        ).join('<br>');

        resultPanel.innerHTML = `
            <div class="alert alert-success">
                <strong>${result.dids.length} DID đăng ký thành công</strong><br>
                ${didsHtml}
            </div>
        `;
        resultPanel.style.display = 'block';

        // Refresh chain info to show new blocks
        loadChainInfo();
    } catch (error) {
        showError(error.message, 'registryResultPanel');
    } finally {
        disableButton('btnGenerateDemoDIDs', false);
    }
}

async function generateDemoVC() {
    disableButton('btnGenerateDemoVC', true);
    try {
        const result = await apiFetch('/api/vc/eligibility/generate-demo', {
            method: 'POST',
        });

        // Store VC locally
        issuedVCs.push({
            vcId: result.vcId,
            issuerDID: result.issuerDID,
            subjectDID: result.subjectDID,
            type: 'Eligibility',
        });

        updateVCRegistry();

        const resultPanel = document.getElementById('registryResultPanel');
        resultPanel.innerHTML = `
            <div class="alert alert-success">
                <strong>VC demo cấp thành công</strong><br>
                <small>VC ID: ${result.vcId}</small><br>
                <small>Issuer: ${result.issuerDID}</small><br>
                <small>Subject: ${result.subjectDID}</small><br>
                <small>Standards: ${result.standards}</small><br>
                <small>Tx Hash: <span class="monospace text-break">${result.txHash}</span></small>
            </div>
        `;
        resultPanel.style.display = 'block';

        loadChainInfo();
    } catch (error) {
        showError(error.message, 'registryResultPanel');
    } finally {
        disableButton('btnGenerateDemoVC', false);
    }
}

function setupAutoFillDID() {
    document.getElementById('btnAutoFillDID').addEventListener('click', () => {
        const count = registeredDIDs.size;
        const roles = ['vendor', 'buyer', 'auditor'];
        const role = roles[count % roles.length];
        const idx = count + 1;

        document.getElementById('modalDID').value = `did:demo:${role}${idx}`;
        // Generate a random hex key
        const array = new Uint8Array(32);
        crypto.getRandomValues(array);
        const hexKey = Array.from(array).map((b) => b.toString(16).padStart(2, '0')).join('');
        document.getElementById('modalPublicKey').value = hexKey;
        document.getElementById('modalRole').value = role;
    });
}

function setupAutoFillVC() {
    document.getElementById('btnAutoFillVC').addEventListener('click', () => {
        const ts = Date.now();
        document.getElementById('modalVCID').value = `vc-elig-${ts}`;

        // Try to use registered DIDs
        const dids = Array.from(registeredDIDs.keys());
        if (dids.length >= 2) {
            document.getElementById('modalIssuerDID').value = dids[0];
            document.getElementById('modalSubjectDID').value = dids[1];
        } else {
            document.getElementById('modalIssuerDID').value = 'did:demo:vendor1';
            document.getElementById('modalSubjectDID').value = 'did:demo:buyer1';
        }
        document.getElementById('modalStandards').value = 'ISO 27001, NIST SP 800-218';
    });
}

// ============================================================================
// Scenario 1: Full Disclosure (Tab 3)
// ============================================================================

// Store scenario 1 result for buyer verification step
let kb1Result = null;

function setupFullDisclosure() {
    // Vendor action: publish SBOM VC
    document.getElementById('btnFullDisclosure').addEventListener('click', async () => {
        disableButton('btnFullDisclosure', true);

        try {
            const vcId = `vc-full-${Date.now()}`;

            const result = await apiFetch('/api/scenario/full-disclosure', {
                method: 'POST',
                body: JSON.stringify({ vcId }),
            });

            kb1Result = result;

            // Show Vendor result section
            document.getElementById('kb1VendorResult').style.display = 'block';
            document.getElementById('kb1ComputedHash').textContent = result.sbomHash || '--';
            document.getElementById('kb1TxHash').textContent = result.txHash || '--';
            document.getElementById('kb1BlockNumber').textContent = result.blockNumber || '--';

            // Display SBOM content in Vendor section
            if (result.sbom) {
                document.getElementById('kb1SbomFormat').textContent = result.sbom.bomFormat || '--';
                document.getElementById('kb1SbomVersion').textContent = result.sbom.specVersion || '--';
                document.getElementById('kb1ComponentCount').textContent = result.componentCount || '--';

                const components = result.sbom.components || result.components || [];
                let tableHtml = '';
                components.forEach((comp) => {
                    const licenseList = comp.licenses || [];
                    const licenseName = licenseList[0]?.license?.name || '--';
                    tableHtml += `
                        <tr>
                            <td>${comp.name}</td>
                            <td>${comp.version}</td>
                            <td>${comp.supplier?.name || '--'}</td>
                            <td>${licenseName}</td>
                            <td><small>${comp.purl || '--'}</small></td>
                        </tr>
                    `;
                });
                document.getElementById('kb1ComponentsTable').innerHTML =
                    tableHtml || '<tr><td colspan="5" class="text-muted">Không có thành phần</td></tr>';
            }

            // Show Buyer section with hashes pre-filled, but verification not yet done
            document.getElementById('kb1BuyerSection').style.display = 'block';
            document.getElementById('kb1BuyerComputedHash').textContent = result.sbomHash || '--';
            document.getElementById('kb1OnChainHash').textContent = result.onChainHash || '--';
            document.getElementById('kb1VerifyResult').style.display = 'none';

            loadChainInfo();
        } catch (error) {
            document.getElementById('kb1VendorResult').style.display = 'block';
            document.getElementById('kb1VendorResult').innerHTML =
                `<div class="alert alert-danger">Lỗi: ${error.message}</div>`;
        } finally {
            disableButton('btnFullDisclosure', false);
        }
    });

    // Buyer action: verify hash
    document.getElementById('btnKb1Verify').addEventListener('click', () => {
        if (!kb1Result) return;

        const isMatch = kb1Result.hashMatch;
        const matchStatus = isMatch
            ? '[OK] Hợp lệ — Hash khớp, SBOM chưa bị chỉnh sửa'
            : '[ERROR] Không hợp lệ — Hash không khớp, SBOM có thể đã bị thay đổi';
        const matchClass = isMatch ? 'match-yes' : 'match-no';

        document.getElementById('kb1VerifyResult').style.display = 'block';
        document.getElementById('kb1MatchStatus').innerHTML =
            `<span class="${matchClass}">${matchStatus}</span>`;
    });
}

// ============================================================================
// Scenario 2: Selective Disclosure (Tab 4)
// ============================================================================

async function loadSelectiveDisclosureAttributes() {
    if (!merkleTree || !merkleTree.leaves || merkleTree.leaves.length === 0) {
        document.getElementById('kb2AttributeList').innerHTML =
            '<small class="text-muted">Merkle tree chưa sẵn sàng. Vui lòng tạo SBOM trước.</small>';
        return;
    }

    // Group leaves by component
    const components = {};
    merkleTree.leaves.forEach((leaf, idx) => {
        let component = '?', field = '?', value = '';
        if (merkleTree.labels && merkleTree.labels[idx]) {
            const parts = merkleTree.labels[idx].split(' / ');
            component = parts[0] || '?';
            field = parts[1] || '?';
        } else {
            try {
                const parsed = JSON.parse(leaf);
                component = parsed.component || '?';
                field = parsed.field || '?';
                value = typeof parsed.value === 'object'
                    ? (parsed.value?.name || JSON.stringify(parsed.value))
                    : parsed.value;
                field = `${field}: ${value}`;
            } catch {
                field = leaf.length > 60 ? leaf.substring(0, 60) + '...' : leaf;
            }
        }
        if (!components[component]) components[component] = [];
        components[component].push({ idx, field });
    });

    let html = '';
    for (const [comp, attrs] of Object.entries(components)) {
        html += `<div class="mb-3">
            <div class="d-flex align-items-center mb-1">
                <strong class="me-2">${comp}</strong>
                <button class="btn btn-outline-secondary btn-sm py-0 px-1" style="font-size:0.7rem;"
                    onclick="this.closest('.mb-3').querySelectorAll('input[type=checkbox]').forEach(c=>c.checked=!c.checked)">
                    Đảo chọn
                </button>
            </div>`;
        attrs.forEach(({ idx, field }) => {
            html += `
                <div class="form-check ms-3">
                    <input class="form-check-input kb2-attr-checkbox" type="checkbox" value="${idx}" id="attr${idx}">
                    <label class="form-check-label" for="attr${idx}">
                        <small>${field}</small>
                    </label>
                </div>`;
        });
        html += `</div>`;
    }

    document.getElementById('kb2AttributeList').innerHTML = html;
}

// Store scenario 2 result for buyer verification step
let kb2Result = null;

function setupSelectiveDisclosure() {
    // Vendor action: disclose selected attributes
    document.getElementById('btnSelectiveDisclosure').addEventListener('click', async () => {
        const checkboxes = document.querySelectorAll('.kb2-attr-checkbox:checked');
        const indices = Array.from(checkboxes).map((cb) => parseInt(cb.value));

        if (indices.length === 0) {
            alert('Vui lòng chọn ít nhất một thuộc tính');
            return;
        }

        disableButton('btnSelectiveDisclosure', true);

        try {
            const vcId = `vc-selective-${Date.now()}`;

            const result = await apiFetch('/api/scenario/selective-disclosure', {
                method: 'POST',
                body: JSON.stringify({ vcId, attributeIndices: indices }),
            });

            kb2Result = result;

            // --- Vendor table: full SBOM with disclosure markers ---
            let vendorHtml = '';
            (result.allAttributes || []).forEach((attr) => {
                const disclosed = attr.disclosed;
                const bgClass = disclosed ? 'style="background-color: #d4edda;"' : '';
                vendorHtml += `
                    <tr ${bgClass}>
                        <td><small>${attr.component}</small></td>
                        <td><small>${attr.field}</small></td>
                        <td><small>${attr.value}</small></td>
                        <td>${disclosed
                            ? '<span class="badge bg-success">Tiết lộ</span>'
                            : '<span class="badge bg-secondary">Ẩn</span>'}</td>
                    </tr>
                `;
            });
            document.getElementById('kb2VendorTable').innerHTML = vendorHtml;
            document.getElementById('kb2ResultPanel').style.display = 'block';

            // --- Buyer section: only show disclosed attributes (Buyer doesn't know hidden ones) ---
            const proofMapInit = {};
            (result.proofs || []).forEach((p) => { proofMapInit[p.attributeIndex] = p; });

            let buyerHtml = '';
            (result.allAttributes || []).forEach((attr) => {
                if (!attr.disclosed) return; // Buyer doesn't see undisclosed attributes at all
                const proof = proofMapInit[attr.index];
                const leafHash = proof?.leafHash || '--';
                buyerHtml += `
                    <tr>
                        <td><small>${attr.component}</small></td>
                        <td><small>${attr.field}</small></td>
                        <td><small>${attr.value}</small></td>
                        <td><small class="monospace text-break" style="font-size:0.75rem;">${leafHash}</small></td>
                    </tr>
                `;
            });
            document.getElementById('kb2BuyerTable').innerHTML = buyerHtml;

            // Show Merkle info
            document.getElementById('kb2MerkleRoot').textContent = result.merkleRoot || '--';
            document.getElementById('kb2TotalAttrs').textContent = result.totalAttributes;
            document.getElementById('kb2SelectedAttrs').textContent = result.selectedAttributes;

            // Show buyer section, hide proof results until verify button clicked
            document.getElementById('kb2BuyerSection').style.display = 'block';
            document.getElementById('kb2ProofsContainer').style.display = 'none';

            loadChainInfo();
        } catch (error) {
            showError(error.message, 'kb2ResultPanel');
        } finally {
            disableButton('btnSelectiveDisclosure', false);
        }
    });

    // Buyer action: verify Merkle proofs
    document.getElementById('btnKb2Verify').addEventListener('click', () => {
        if (!kb2Result) return;

        const proofMap = {};
        (kb2Result.proofs || []).forEach((p) => { proofMap[p.attributeIndex] = p; });

        // Update buyer table with verification results (only disclosed rows)
        let buyerHtml = '';
        (kb2Result.allAttributes || []).forEach((attr) => {
            if (!attr.disclosed) return;
            const proof = proofMap[attr.index];
            const verified = proof?.verified;
            const leafHash = proof?.leafHash || '--';
            buyerHtml += `
                <tr>
                    <td><small>${attr.component}</small></td>
                    <td><small>${attr.field}</small></td>
                    <td><small>${attr.value}</small></td>
                    <td><small class="monospace text-break" style="font-size:0.75rem;">${leafHash}</small>
                        <br>${verified
                            ? '<span class="valid-proof">[OK] Hợp lệ</span>'
                            : '<span class="invalid-proof">[ERROR] Không hợp lệ</span>'}</td>
                </tr>
            `;
        });
        document.getElementById('kb2BuyerTable').innerHTML = buyerHtml;

        // Show proof details
        let proofsHtml = '';
        (kb2Result.proofs || []).forEach((proof) => {
            const isValid = proof.verified ? '[OK] Hợp lệ' : '[ERROR] Không hợp lệ';
            const validClass = proof.verified ? 'valid-proof' : 'invalid-proof';

            let attrDisplay = '';
            try {
                const parsed = JSON.parse(proof.attributeData);
                const value = typeof parsed.value === 'object'
                    ? (parsed.value?.name || JSON.stringify(parsed.value))
                    : parsed.value;
                attrDisplay = `${parsed.component} / ${parsed.field}: ${value}`;
            } catch { attrDisplay = proof.attributeData; }

            let proofPathHtml = '';
            (proof.proof || []).forEach((step) => {
                proofPathHtml += `<small class="monospace text-sm d-block text-break">${step[1] === 'L' ? '← ' : '→ '}${step[0]}</small>`;
            });

            proofsHtml += `
                <div class="mb-2 p-2" style="background-color: #f8f9fa; border-radius: 4px;">
                    <div class="d-flex justify-content-between align-items-center mb-1">
                        <strong>${attrDisplay}</strong>
                        <span class="${validClass}">${isValid}</span>
                    </div>
                    <div><small class="text-muted">Merkle path (${proof.proof?.length || 0} bước):</small> ${proofPathHtml}</div>
                </div>
            `;
        });

        document.getElementById('kb2ProofsContainer').innerHTML =
            proofsHtml || '<small class="text-muted">Không có proofs</small>';
        document.getElementById('kb2ProofsContainer').style.display = 'block';
    });
}

// ============================================================================
// Scenario 3: ZKP Need-to-Know (Tab 5)
// ============================================================================

// Store scenario 3 result for buyer verification step
let kb3Result = null;

function setupZKP() {
    // Vendor action: init ZKP commitment
    document.getElementById('btnZKPInit').addEventListener('click', async () => {
        disableButton('btnZKPInit', true);

        try {
            const vcId = `vc-zkp-${Date.now()}`;

            const result = await apiFetch('/api/scenario/zkp-init', {
                method: 'POST',
                body: JSON.stringify({ vcId }),
            });

            document.getElementById('kb3InitResult').style.display = 'block';
            document.getElementById('kb3PublicKey').textContent = result.zkpPublicKey;

            // Enable query step
            document.getElementById('kb3ComponentName').disabled = false;
            document.getElementById('kb3ComponentVersion').disabled = false;
            document.getElementById('kb3QueryType').disabled = false;
            document.getElementById('btnZKPQuery').disabled = false;
        } catch (error) {
            showError(error.message, 'kb3InitResult');
        } finally {
            disableButton('btnZKPInit', false);
        }
    });

    // Buyer sends query -> Vendor creates proof
    document.getElementById('btnZKPQuery').addEventListener('click', async () => {
        const componentName = document.getElementById('kb3ComponentName').value.trim();
        const componentVersion = document.getElementById('kb3ComponentVersion').value.trim();
        const queryType = document.getElementById('kb3QueryType').value;

        if (!componentName || !componentVersion) {
            alert('Vui lòng điền đầy đủ thông tin');
            return;
        }

        disableButton('btnZKPQuery', true);

        try {
            const vcId = `vc-zkp-${Date.now()}`;

            const result = await apiFetch('/api/scenario/zkp-query', {
                method: 'POST',
                body: JSON.stringify({
                    vcId,
                    componentName,
                    componentVersion,
                    queryType,
                }),
            });

            kb3Result = result;

            // Show Vendor response (proof data)
            document.getElementById('kb3ResultPanel').style.display = 'block';
            document.getElementById('kb3Query').textContent = result.query || '--';
            document.getElementById('kb3Assertion').textContent = result.assertion || '--';
            document.getElementById('kb3ProofR').textContent = result.proof?.R || '--';
            document.getElementById('kb3ProofS').textContent = result.proof?.s || '--';
            document.getElementById('kb3ErrorMessage').style.display = 'none';

            // Show Buyer verify section, hide result until button clicked
            document.getElementById('kb3BuyerSection').style.display = 'block';
            document.getElementById('kb3VerifyResult').style.display = 'none';
        } catch (error) {
            document.getElementById('kb3ResultPanel').style.display = 'block';
            document.getElementById('kb3ErrorMessage').style.display = 'block';
            document.getElementById('kb3ErrorMessage').textContent = 'Lỗi: ' + error.message;
        } finally {
            disableButton('btnZKPQuery', false);
        }
    });

    // Buyer action: verify the Schnorr proof
    document.getElementById('btnKb3Verify').addEventListener('click', () => {
        if (!kb3Result) return;

        const isValid = kb3Result.verification;
        const validText = isValid
            ? '[OK] Hợp lệ — Mệnh đề của Vendor được xác nhận đúng (g^s ≡ R · y^c mod p)'
            : '[ERROR] Không hợp lệ — Proof không hợp lệ, mệnh đề của Vendor không được xác nhận';
        const validClass = isValid ? 'valid-proof' : 'invalid-proof';

        document.getElementById('kb3VerifyResult').style.display = 'block';
        document.getElementById('kb3ProofValid').innerHTML =
            `<span class="${validClass}">${validText}</span>`;
    });
}

// ============================================================================
// Registry Persistence (load from server on init)
// ============================================================================

async function loadRegistries() {
    try {
        const data = await apiFetch('/api/registries');

        // Restore DIDs
        if (data.dids && data.dids.length > 0) {
            data.dids.forEach((d) => {
                registeredDIDs.set(d.did, {
                    role: d.role,
                    publicKey: d.publicKey,
                    active: true,
                });
            });
            updateDIDRegistry();
        }

        // Restore VCs
        if (data.vcs && data.vcs.length > 0) {
            data.vcs.forEach((vc) => {
                issuedVCs.push({
                    vcId: vc.vcId,
                    issuerDID: vc.issuerDID,
                    subjectDID: vc.subjectDID,
                    type: vc.type || 'Eligibility',
                });
            });
            updateVCRegistry();
        }
    } catch (error) {
        console.error('Error loading registries:', error);
    }
}

// ============================================================================
// Refresh & Initialization
// ============================================================================

document.getElementById('refreshChainBtn').addEventListener('click', () => {
    loadChainInfo();
});

async function initializeApp() {
    try {
        // Load initial data
        await loadChainInfo();
        await loadSBOM();
        await loadSelectiveDisclosureAttributes();

        // Setup event listeners
        setupSBOMUpload();
        document.getElementById('btnGenerateDemo').addEventListener('click', generateDemoSBOM);

        setupDIDRegistry();
        setupVCRegistry();

        // Load persisted registries from server (survives restart)
        await loadRegistries();

        document.getElementById('btnGenerateDemoDIDs').addEventListener('click', generateDemoDIDs);
        setupAutoFillDID();
        document.getElementById('btnGenerateDemoVC').addEventListener('click', generateDemoVC);
        setupAutoFillVC();

        setupFullDisclosure();
        setupSelectiveDisclosure();
        setupZKP();
    } catch (error) {
        console.error('Initialization error:', error);
    }
}

// Start app when DOM is ready
document.addEventListener('DOMContentLoaded', initializeApp);
