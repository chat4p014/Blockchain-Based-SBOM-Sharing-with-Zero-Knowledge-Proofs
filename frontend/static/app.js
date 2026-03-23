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
                <small class="monospace text-sm d-block text-truncate">${formatHash(block.hash)}</small>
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
            option.textContent = `Account ${idx}: ${formatHash(account)}`;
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
                    <small>Tx Hash: ${formatHash(result.txHash)}</small><br>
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
                <td><small class="monospace text-sm">${formatHash(value.publicKey || '0x...')}</small></td>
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
                    <small>Tx Hash: ${formatHash(result.txHash)}</small><br>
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
                <td><small>${formatHash(vc.issuerDID)}</small></td>
                <td><small>${formatHash(vc.subjectDID)}</small></td>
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
            `<small>${d.did} (${d.role}) - Tx: ${formatHash(d.txHash)}</small>`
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
                <small>Tx Hash: ${formatHash(result.txHash)}</small>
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

function setupFullDisclosure() {
    document.getElementById('btnFullDisclosure').addEventListener('click', async () => {
        disableButton('btnFullDisclosure', true);

        try {
            const vcId = `vc-full-${Date.now()}`;

            const result = await apiFetch('/api/scenario/full-disclosure', {
                method: 'POST',
                body: JSON.stringify({ vcId }),
            });

            const isMatch = result.hashMatch;
            const matchStatus = isMatch ? '[OK] Hợp lệ' : '[ERROR] Không hợp lệ';
            const matchClass = isMatch ? 'match-yes' : 'match-no';

            document.getElementById('kb1ResultPanel').style.display = 'block';
            document.getElementById('kb1ComputedHash').textContent = formatHash(result.sbomHash);
            document.getElementById('kb1OnChainHash').textContent = formatHash(result.onChainHash);
            document.getElementById('kb1MatchStatus').innerHTML =
                `<span class="${matchClass}">${matchStatus}</span>`;
            document.getElementById('kb1TxHash').textContent = formatHash(result.txHash || '--');
            document.getElementById('kb1BlockNumber').textContent = result.blockNumber || '--';

            // Display full SBOM content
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

            // Refresh chain info
            loadChainInfo();
        } catch (error) {
            showError(error.message, 'kb1ResultPanel');
        } finally {
            disableButton('btnFullDisclosure', false);
        }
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

function setupSelectiveDisclosure() {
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

            // --- NCC (Vendor) table: full SBOM, with disclosure markers ---
            let vendorHtml = '';
            let buyerHtml = '';
            const proofMap = {};
            (result.proofs || []).forEach((p) => { proofMap[p.attributeIndex] = p; });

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

                if (disclosed) {
                    const proof = proofMap[attr.index];
                    const verified = proof?.verified;
                    buyerHtml += `
                        <tr>
                            <td><small>${attr.component}</small></td>
                            <td><small>${attr.field}</small></td>
                            <td><small>${attr.value}</small></td>
                            <td>${verified
                                ? '<span class="valid-proof">[OK]</span>'
                                : '<span class="invalid-proof">[ERROR]</span>'}</td>
                        </tr>
                    `;
                } else {
                    buyerHtml += `
                        <tr style="background-color: #f0f0f0;">
                            <td><small class="text-muted">${attr.component}</small></td>
                            <td><small class="text-muted">${attr.field}</small></td>
                            <td><small class="text-muted">******</small></td>
                            <td><span class="badge bg-dark">Không được tiết lộ</span></td>
                        </tr>
                    `;
                }
            });

            document.getElementById('kb2VendorTable').innerHTML = vendorHtml;
            document.getElementById('kb2BuyerTable').innerHTML = buyerHtml;

            // --- Merkle info ---
            document.getElementById('kb2MerkleRoot').textContent = formatHash(result.merkleRoot);
            document.getElementById('kb2TotalAttrs').textContent = result.totalAttributes;
            document.getElementById('kb2SelectedAttrs').textContent = result.selectedAttributes;

            // --- Proof details ---
            let proofsHtml = '';
            (result.proofs || []).forEach((proof) => {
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
                (proof.proof || []).forEach((step, i) => {
                    if (i < 3) {
                        proofPathHtml += `<small class="monospace text-sm d-block">${step[1] === 'L' ? '← ' : '→ '}${formatHash(step[0])}</small>`;
                    }
                });
                if ((proof.proof || []).length > 3) {
                    proofPathHtml += `<small class="text-muted">... ${proof.proof.length - 3} bước nữa</small>`;
                }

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

            document.getElementById('kb2ResultPanel').style.display = 'block';
            loadChainInfo();
        } catch (error) {
            showError(error.message, 'kb2ResultPanel');
        } finally {
            disableButton('btnSelectiveDisclosure', false);
        }
    });
}

// ============================================================================
// Scenario 3: ZKP Need-to-Know (Tab 5)
// ============================================================================

function setupZKP() {
    document.getElementById('btnZKPInit').addEventListener('click', async () => {
        disableButton('btnZKPInit', true);

        try {
            const vcId = `vc-zkp-${Date.now()}`;

            const result = await apiFetch('/api/scenario/zkp-init', {
                method: 'POST',
                body: JSON.stringify({ vcId }),
            });

            document.getElementById('kb3InitResult').style.display = 'block';
            document.getElementById('kb3PublicKey').textContent = formatHash(result.zkpPublicKey);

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

            const isValid = result.verification ? '[OK]' : '[ERROR]';
            const validClass = result.verification ? 'valid-proof' : 'invalid-proof';

            document.getElementById('kb3ResultPanel').style.display = 'block';
            document.getElementById('kb3Query').textContent = result.query || '--';
            document.getElementById('kb3Assertion').textContent = result.assertion || '--';
            document.getElementById('kb3ProofValid').innerHTML =
                `<span class="${validClass}">${isValid}</span>`;
            document.getElementById('kb3ProofR').textContent = formatHash(result.proof?.R || '--');
            document.getElementById('kb3ProofS').textContent = formatHash(result.proof?.s || '--');
            document.getElementById('kb3ErrorMessage').style.display = 'none';
        } catch (error) {
            document.getElementById('kb3ResultPanel').style.display = 'block';
            document.getElementById('kb3ErrorMessage').style.display = 'block';
            document.getElementById('kb3ErrorMessage').textContent = 'Lỗi: ' + error.message;
        } finally {
            disableButton('btnZKPQuery', false);
        }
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
