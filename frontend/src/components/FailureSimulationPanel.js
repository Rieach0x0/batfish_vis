/**
 * Failure Simulation Panel Component.
 *
 * Provides UI for node/interface failure simulation:
 * - Select nodes or interfaces to simulate as failed
 * - Test reachability with failures applied
 * - View alternate paths and impact analysis
 */

import verificationService from '../services/verificationService.js';

/**
 * Create failure simulation panel component.
 *
 * @param {HTMLElement} container - Container element
 * @param {string} snapshotName - Active snapshot name
 * @param {string} networkName - Network name
 * @param {Array<Object>} nodeList - List of nodes with interfaces
 * @param {Object} options - Optional configuration
 * @param {Function} options.onPathSelect - Callback when alternate path is selected
 * @returns {Object} Component API
 */
export function createFailureSimulationPanel(container, snapshotName, networkName = 'default', nodeList = [], options = {}) {
  let isLoading = false;
  let isLoadingInterfaces = false;
  let simulationResult = null;
  let selectedPathIndex = null;

  // Normalize nodeList to objects with hostname property
  let normalizedNodeList = nodeList.map(node =>
    typeof node === 'string' ? { hostname: node } : node
  );

  // Form values
  let formValues = {
    srcNode: '',
    dstIp: '',
    failedNodes: [],
    failedInterfaces: [],
    protocol: ''
  };

  // Pre-select failed node if provided
  if (options.preselectedFailedNode) {
    formValues.failedNodes = [options.preselectedFailedNode];
  }

  // Available interfaces per node
  let nodeInterfaces = {};

  const onPathSelect = options.onPathSelect || null;
  const onClose = options.onClose || null;

  /**
   * Load interface information for all nodes.
   */
  async function loadNodeInterfaces() {
    isLoadingInterfaces = true;
    render();

    try {
      // Fetch interface information for each node
      for (const node of normalizedNodeList) {
        try {
          const response = await fetch(
            `/api/topology/nodes/${encodeURIComponent(node.hostname)}/details?snapshot=${encodeURIComponent(snapshotName)}&network=${encodeURIComponent(networkName)}`
          );
          if (response.ok) {
            const nodeDetail = await response.json();
            if (nodeDetail.interfaces && nodeDetail.interfaces.length > 0) {
              nodeInterfaces[node.hostname] = nodeDetail.interfaces.map(iface => iface.name);
            }
          }
        } catch (err) {
          console.warn(`Failed to load interfaces for ${node.hostname}:`, err);
        }
      }
    } catch (error) {
      console.error('Failed to load node interfaces:', error);
    } finally {
      isLoadingInterfaces = false;
      render();
    }
  }

  /**
   * Render the panel.
   */
  function render() {
    const nodeOptions = normalizedNodeList.map(node =>
      `<option value="${node.hostname}" ${node.hostname === formValues.srcNode ? 'selected' : ''}>${node.hostname}</option>`
    ).join('');

    container.innerHTML = `
      <div class="failure-simulation-panel">
        <div class="panel-content">
          <div class="form-section">
            <h4>シミュレーション設定</h4>
            <p class="description">ノードまたはインターフェースの障害をシミュレートし、迂回経路を分析します</p>

            <div class="form-group">
              <label for="simSrcNode">送信元ノード *</label>
              <select id="simSrcNode" class="form-control" required>
                <option value="">-- ノードを選択 --</option>
                ${nodeOptions}
              </select>
            </div>

            <div class="form-group">
              <label for="simDstIp">宛先IPアドレス *</label>
              <input type="text" id="simDstIp" class="form-control" placeholder="10.0.0.1" value="${formValues.dstIp}" required>
            </div>

            <div class="form-group">
              <label for="simProtocol">プロトコル</label>
              <select id="simProtocol" class="form-control">
                <option value="" ${formValues.protocol === '' ? 'selected' : ''}>すべて</option>
                <option value="ICMP" ${formValues.protocol === 'ICMP' ? 'selected' : ''}>ICMP</option>
                <option value="TCP" ${formValues.protocol === 'TCP' ? 'selected' : ''}>TCP</option>
                <option value="UDP" ${formValues.protocol === 'UDP' ? 'selected' : ''}>UDP</option>
              </select>
            </div>

            <div class="form-group">
              <label>障害ノード</label>
              <div class="multi-select-container" id="failedNodesContainer">
                ${renderNodeCheckboxes()}
              </div>
              <small>障害を発生させるノードを選択</small>
            </div>


            <button id="runSimulation" class="btn btn-primary" ${isLoading ? 'disabled' : ''}>
              ${isLoading ? 'シミュレーション中...' : '障害シミュレーション実行'}
            </button>
          </div>

          <div class="result-section">
            ${renderSimulationResult()}
          </div>
        </div>
      </div>
    `;

    attachEventListeners();
  }

  /**
   * Render node checkboxes for failure selection.
   */
  function renderNodeCheckboxes() {
    if (normalizedNodeList.length === 0) {
      return '<p class="empty-state">ノードがありません</p>';
    }

    return `
      <div class="checkbox-grid">
        ${normalizedNodeList.map(node => `
          <label class="checkbox-label">
            <input type="checkbox" name="failedNode" value="${node.hostname}"
                   ${formValues.failedNodes.includes(node.hostname) ? 'checked' : ''}>
            ${node.hostname}
          </label>
        `).join('')}
      </div>
    `;
  }

  /**
   * Render interface selector.
   */
  function renderInterfaceSelector() {
    if (isLoadingInterfaces) {
      return '<p class="loading-state">インターフェース情報を読み込み中...</p>';
    }

    const nodesWithInterfaces = normalizedNodeList.filter(node =>
      nodeInterfaces[node.hostname] && nodeInterfaces[node.hostname].length > 0
    );

    if (nodesWithInterfaces.length === 0) {
      return '<p class="empty-state">インターフェース情報がありません（ノード障害のみ選択可能）</p>';
    }

    return `
      <div class="interface-tree">
        ${nodesWithInterfaces.map(node => `
          <div class="node-interfaces">
            <div class="node-header">${node.hostname}</div>
            <div class="interface-list">
              ${(nodeInterfaces[node.hostname] || []).map(iface => {
                const interfaceId = `${node.hostname}:${iface}`;
                return `
                  <label class="checkbox-label">
                    <input type="checkbox" name="failedInterface" value="${interfaceId}"
                           ${formValues.failedInterfaces.includes(interfaceId) ? 'checked' : ''}>
                    ${iface}
                  </label>
                `;
              }).join('')}
            </div>
          </div>
        `).join('')}
      </div>
    `;
  }

  /**
   * Render simulation result.
   */
  function renderSimulationResult() {
    if (!simulationResult) {
      return '<div class="empty-state">シミュレーション結果がここに表示されます</div>';
    }

    // Map backend response fields to display values
    const {
      original_path_exists,
      alternate_path_exists,
      is_spof,
      failed_components,
      execution_time_ms,
      original_trace,
      alternate_trace
    } = simulationResult;

    const hasAlternatePath = alternate_path_exists;
    const alternatePaths = alternate_trace ? [alternate_trace] : [];

    return `
      <div class="simulation-result ${hasAlternatePath ? 'result-success' : 'result-warning'}">
        <div class="result-summary">
          <h4>${hasAlternatePath ? '迂回経路あり' : '到達不可（SPOF）'}</h4>
          <div class="summary-details">
            <p><strong>元の経路:</strong> ${original_path_exists ? '存在' : '存在しない'}</p>
            <p><strong>迂回経路:</strong> ${alternate_path_exists ? '存在' : '存在しない'}</p>
            <p><strong>単一障害点(SPOF):</strong> ${is_spof ? '<span class="spof-warning">はい</span>' : 'いいえ'}</p>
            <p><strong>障害コンポーネント:</strong> ${failed_components && failed_components.length > 0 ? failed_components.join(', ') : 'なし'}</p>
            <p><strong>実行時間:</strong> ${execution_time_ms}ms</p>
          </div>
        </div>

        ${original_trace ? `
          <div class="original-path">
            <h5>元の経路</h5>
            <div class="path-item">
              <div class="path-header">
                <span class="path-disposition ${original_trace.disposition ? original_trace.disposition.toLowerCase() : ''}">${original_trace.disposition || 'N/A'}</span>
              </div>
              <div class="path-hops">
                ${renderPathHops(original_trace.hops)}
              </div>
            </div>
          </div>
        ` : ''}

        ${hasAlternatePath && alternatePaths.length > 0 ? `
          <div class="alternate-paths">
            <h5>迂回経路</h5>
            <div class="path-list">
              ${alternatePaths.map((path, index) => `
                <div class="path-item ${selectedPathIndex === index ? 'selected' : ''}" data-index="${index}">
                  <div class="path-header">
                    <span class="path-number">経路 ${index + 1}</span>
                    <span class="path-disposition ${path.disposition ? path.disposition.toLowerCase() : ''}">${path.disposition || 'N/A'}</span>
                  </div>
                  <div class="path-hops">
                    ${renderPathHops(path.hops)}
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        ` : ''}

        ${is_spof ? `
          <div class="no-path-warning spof-alert">
            <p><strong>警告:</strong> このノード/インターフェースは単一障害点（SPOF）です。</p>
            <p>障害が発生した場合、宛先への到達経路がなくなります。</p>
            <p>ネットワーク冗長性の追加を検討してください。</p>
          </div>
        ` : ''}
      </div>
    `;
  }

  /**
   * Render path hops.
   */
  function renderPathHops(hops) {
    if (!hops || hops.length === 0) {
      return '<span class="no-hops">ホップ情報なし</span>';
    }

    return `
      <div class="hops-flow">
        ${hops.map((hop, index) => `
          <span class="hop">
            <span class="hop-node">${hop.node}</span>
            ${hop.interface_out ? `<span class="hop-interface">(${hop.interface_out})</span>` : ''}
          </span>
          ${index < hops.length - 1 ? '<span class="hop-arrow">→</span>' : ''}
        `).join('')}
      </div>
    `;
  }

  /**
   * Attach event listeners.
   */
  function attachEventListeners() {
    // Source node selection
    const srcNodeSelect = container.querySelector('#simSrcNode');
    if (srcNodeSelect) {
      srcNodeSelect.addEventListener('change', (event) => {
        formValues.srcNode = event.target.value;
      });
    }

    // Destination IP
    const dstIpInput = container.querySelector('#simDstIp');
    if (dstIpInput) {
      dstIpInput.addEventListener('input', (event) => {
        formValues.dstIp = event.target.value.trim();
      });
    }

    // Protocol selection
    const protocolSelect = container.querySelector('#simProtocol');
    if (protocolSelect) {
      protocolSelect.addEventListener('change', (event) => {
        formValues.protocol = event.target.value;
      });
    }

    // Failed nodes checkboxes
    container.querySelectorAll('input[name="failedNode"]').forEach(checkbox => {
      checkbox.addEventListener('change', () => {
        updateFailedNodes();
      });
    });

    // Failed interfaces checkboxes
    container.querySelectorAll('input[name="failedInterface"]').forEach(checkbox => {
      checkbox.addEventListener('change', () => {
        updateFailedInterfaces();
      });
    });

    // Run simulation button
    const runBtn = container.querySelector('#runSimulation');
    if (runBtn) {
      runBtn.addEventListener('click', handleRunSimulation);
    }

    // Path item clicks
    container.querySelectorAll('.path-item').forEach(item => {
      item.addEventListener('click', () => {
        const index = parseInt(item.dataset.index, 10);
        handlePathSelect(index);
      });
    });
  }

  /**
   * Update failed nodes from checkboxes.
   */
  function updateFailedNodes() {
    const checkboxes = container.querySelectorAll('input[name="failedNode"]:checked');
    formValues.failedNodes = Array.from(checkboxes).map(cb => cb.value);
  }

  /**
   * Update failed interfaces from checkboxes.
   */
  function updateFailedInterfaces() {
    const checkboxes = container.querySelectorAll('input[name="failedInterface"]:checked');
    formValues.failedInterfaces = Array.from(checkboxes).map(cb => cb.value);
  }

  /**
   * Handle run simulation.
   */
  async function handleRunSimulation() {
    // Save form values before render
    const srcNode = container.querySelector('#simSrcNode')?.value || '';
    const dstIp = container.querySelector('#simDstIp')?.value.trim() || '';
    const protocol = container.querySelector('#simProtocol')?.value || '';

    formValues.srcNode = srcNode;
    formValues.dstIp = dstIp;
    formValues.protocol = protocol;
    updateFailedNodes();
    updateFailedInterfaces();

    if (!srcNode) {
      alert('送信元ノードを選択してください');
      return;
    }

    if (!dstIp) {
      alert('宛先IPアドレスを入力してください');
      return;
    }

    if (formValues.failedNodes.length === 0) {
      alert('障害ノードを少なくとも1つ選択してください');
      return;
    }

    try {
      isLoading = true;
      render();

      simulationResult = await verificationService.simulateFailure(
        snapshotName,
        srcNode,
        dstIp,
        networkName,
        formValues.failedNodes.length > 0 ? formValues.failedNodes : null,
        formValues.failedInterfaces.length > 0 ? formValues.failedInterfaces : null,
        protocol || null
      );
      simulationResult.query_type = 'failure-simulation';

      selectedPathIndex = null;

    } catch (error) {
      console.error('Failed to run simulation:', error);
      alert(`シミュレーションに失敗しました: ${error.message}`);
    } finally {
      isLoading = false;
      render();
    }
  }

  /**
   * Handle path selection.
   */
  function handlePathSelect(index) {
    if (selectedPathIndex === index) {
      // Deselect
      selectedPathIndex = null;
      if (onPathSelect) {
        onPathSelect(null);
      }
    } else {
      selectedPathIndex = index;
      // Use alternate_trace from API response
      if (simulationResult && simulationResult.alternate_trace && index === 0) {
        if (onPathSelect) {
          onPathSelect(simulationResult.alternate_trace);
        }
      }
    }
    render();
  }

  /**
   * Update node list.
   */
  function updateNodeList(nodes) {
    normalizedNodeList = nodes.map(node =>
      typeof node === 'string' ? { hostname: node } : node
    );
    render();
  }

  /**
   * Update node interfaces.
   */
  function updateNodeInterfaces(interfaces) {
    nodeInterfaces = interfaces;
    render();
  }

  /**
   * Pre-select failed node (e.g., from context menu).
   */
  function preselectFailedNode(nodeName) {
    if (!formValues.failedNodes.includes(nodeName)) {
      formValues.failedNodes.push(nodeName);
    }
    render();
  }

  /**
   * Destroy component.
   */
  function destroy() {
    container.innerHTML = '';
  }

  // Initial render
  render();

  return {
    updateNodeList,
    updateNodeInterfaces,
    preselectFailedNode,
    destroy
  };
}
