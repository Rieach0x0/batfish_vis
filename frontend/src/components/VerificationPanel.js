/**
 * Verification Panel Component.
 *
 * Provides UI for executing Batfish verification queries:
 * - Reachability analysis
 * - ACL/filter testing
 * - Routing table inspection
 */

import verificationService from '../services/verificationService.js';
import topologyService from '../services/topologyService.js';

/**
 * Create verification panel component.
 *
 * @param {HTMLElement} container - Container element
 * @param {string} snapshotName - Active snapshot name
 * @param {string} networkName - Network name (default: "default")
 * @param {Object} options - Optional configuration
 * @param {Function} options.onFlowTraceSelect - Callback when flow trace is selected
 * @returns {Object} Component API
 */
export function createVerificationPanel(container, snapshotName, networkName = 'default', options = {}) {
  let currentQueryType = 'reachability';
  let queryHistory = [];
  let isLoading = false;
  let selectedFlowTraceIndex = null;
  let nodeList = [];
  let destinationMode = 'ip'; // 'node' or 'ip'
  let dstNodeIpAddresses = []; // IP addresses for selected destination node
  let isLoadingDstNodeIps = false; // Loading state for fetching IPs

  // Form values to preserve after query execution
  let reachabilityFormValues = {
    srcNode: '',
    dstIp: '',
    dstNode: '',
    dstNodeIp: '', // Selected IP for destination node
    protocol: '', // ICMP, TCP, UDP, or empty for all
    dstPort: '' // Destination port for TCP/UDP
  };

  let aclFormValues = {
    filterName: '',
    srcIp: '',
    dstIp: '',
    protocol: ''
  };

  let routingFormValues = {
    nodesInput: '',
    networkFilter: ''
  };

  let bulkReachabilityFormValues = {
    dstIp: '',
    protocol: '',
    dstPort: '',
    maxParallel: '10'
  };

  const onFlowTraceSelect = options.onFlowTraceSelect || null;

  /**
   * Render the verification panel.
   */
  function render() {
    container.innerHTML = `
      <div class="verification-panel">
        <div class="verification-header">
          <h3>設定検証</h3>
          <div class="query-type-selector">
            <button class="query-type-btn ${currentQueryType === 'reachability' ? 'active' : ''}" data-type="reachability">
              到達性分析
            </button>
            <button class="query-type-btn ${currentQueryType === 'bulk-reachability' ? 'active' : ''}" data-type="bulk-reachability">
              一括到達性
            </button>
            <button class="query-type-btn ${currentQueryType === 'acl' ? 'active' : ''}" data-type="acl">
              ACLテスト
            </button>
            <button class="query-type-btn ${currentQueryType === 'routing' ? 'active' : ''}" data-type="routing">
              ルーティング
            </button>
          </div>
        </div>

        <div class="verification-content">
          <div class="query-form-container">
            ${renderQueryForm()}
          </div>

          <div class="verification-results-container">
            ${renderResults()}
          </div>

          <div class="query-history-container">
            ${renderQueryHistory()}
          </div>
        </div>
      </div>
    `;

    attachEventListeners();
  }

  /**
   * Render query form based on selected query type.
   */
  function renderQueryForm() {
    switch (currentQueryType) {
      case 'reachability':
        // Generate node options for dropdowns with selected values
        const nodeOptions = nodeList.map(node =>
          `<option value="${node.hostname}" ${node.hostname === reachabilityFormValues.srcNode ? 'selected' : ''}>${node.hostname}</option>`
        ).join('');

        const nodeOptionsForDst = nodeList.map(node =>
          `<option value="${node.hostname}" ${node.hostname === reachabilityFormValues.dstNode ? 'selected' : ''}>${node.hostname}</option>`
        ).join('');

        return `
          <div class="query-form">
            <h4>到達性分析</h4>
            <p class="form-description">送信元ノードから宛先への到達可能性をテストします</p>

            <div class="form-group">
              <label for="srcNode">送信元ノード *</label>
              <select id="srcNode" class="form-control" required>
                <option value="">-- 送信元ノードを選択 --</option>
                ${nodeOptions}
              </select>
              <small>このノードの全てのIPアドレスから到達性をテストします</small>
            </div>

            <div class="form-group">
              <label>宛先タイプ *</label>
              <div class="radio-group">
                <label class="radio-label">
                  <input type="radio" name="dstMode" value="ip" ${destinationMode === 'ip' ? 'checked' : ''}>
                  IPアドレス
                </label>
                <label class="radio-label">
                  <input type="radio" name="dstMode" value="node" ${destinationMode === 'node' ? 'checked' : ''}>
                  ノード
                </label>
              </div>
            </div>

            <div class="form-group" id="dstIpGroup" style="display: ${destinationMode === 'ip' ? 'block' : 'none'}">
              <label for="dstIp">宛先IPアドレス *</label>
              <input type="text" id="dstIp" class="form-control" placeholder="2.12.22.2" value="${reachabilityFormValues.dstIp}" ${destinationMode === 'ip' ? 'required' : ''}>
            </div>

            <div class="form-group" id="dstNodeGroup" style="display: ${destinationMode === 'node' ? 'block' : 'none'}">
              <label for="dstNode">宛先ノード *</label>
              <select id="dstNode" class="form-control" ${destinationMode === 'node' ? 'required' : ''}>
                <option value="">-- 宛先ノードを選択 --</option>
                ${nodeOptionsForDst}
              </select>
            </div>

            <div class="form-group" id="dstNodeIpGroup" style="display: ${destinationMode === 'node' && dstNodeIpAddresses.length > 0 ? 'block' : 'none'}">
              <label for="dstNodeIp">宛先IPアドレス *</label>
              ${isLoadingDstNodeIps ? `
                <div class="loading-text">IPアドレスを読み込み中...</div>
              ` : `
                <select id="dstNodeIp" class="form-control" ${destinationMode === 'node' && dstNodeIpAddresses.length > 0 ? 'required' : ''}>
                  <option value="">-- IPアドレスを選択 --</option>
                  ${dstNodeIpAddresses.map(ip =>
                    `<option value="${ip}" ${ip === reachabilityFormValues.dstNodeIp ? 'selected' : ''}>${ip}</option>`
                  ).join('')}
                </select>
              `}
              <small>選択したノードのインターフェースIPアドレス</small>
            </div>

            <div class="form-group">
              <label for="protocol">プロトコル</label>
              <select id="protocol" class="form-control">
                <option value="" ${reachabilityFormValues.protocol === '' ? 'selected' : ''}>すべて</option>
                <option value="ICMP" ${reachabilityFormValues.protocol === 'ICMP' ? 'selected' : ''}>ICMP</option>
                <option value="TCP" ${reachabilityFormValues.protocol === 'TCP' ? 'selected' : ''}>TCP</option>
                <option value="UDP" ${reachabilityFormValues.protocol === 'UDP' ? 'selected' : ''}>UDP</option>
              </select>
              <small>検証するプロトコルを指定</small>
            </div>

            <div class="form-group" id="dstPortGroup" style="display: ${reachabilityFormValues.protocol === 'TCP' || reachabilityFormValues.protocol === 'UDP' ? 'block' : 'none'}">
              <label for="dstPort">宛先ポート番号</label>
              <input type="number" id="dstPort" class="form-control" placeholder="80" min="1" max="65535" value="${reachabilityFormValues.dstPort}">
              <small>TCP/UDP検証時のポート番号（1-65535）</small>
            </div>

            <button id="executeQuery" class="btn btn-primary" ${isLoading ? 'disabled' : ''}>
              ${isLoading ? '実行中...' : 'クエリ実行'}
            </button>
          </div>
        `;

      case 'acl':
        return `
          <div class="query-form">
            <h4>ACLフィルタテスト</h4>
            <p class="form-description">ACL/フィルタルールに対してトラフィックをテストします</p>

            <div class="form-group">
              <label for="filterName">フィルタ/ACL名 *</label>
              <input type="text" id="filterName" class="form-control" placeholder="ACL_WAN" value="${aclFormValues.filterName}" required>
              <small>ワイルドカードマッチングには * を使用</small>
            </div>

            <div class="form-group">
              <label for="srcIp">送信元IPアドレス *</label>
              <input type="text" id="srcIp" class="form-control" placeholder="192.168.1.10" value="${aclFormValues.srcIp}" required>
            </div>

            <div class="form-group">
              <label for="dstIp">宛先IPアドレス *</label>
              <input type="text" id="dstIp" class="form-control" placeholder="10.0.0.5" value="${aclFormValues.dstIp}" required>
            </div>

            <div class="form-group">
              <label for="protocol">プロトコル（任意）</label>
              <select id="protocol" class="form-control">
                <option value="" ${aclFormValues.protocol === '' ? 'selected' : ''}>すべて</option>
                <option value="TCP" ${aclFormValues.protocol === 'TCP' ? 'selected' : ''}>TCP</option>
                <option value="UDP" ${aclFormValues.protocol === 'UDP' ? 'selected' : ''}>UDP</option>
                <option value="ICMP" ${aclFormValues.protocol === 'ICMP' ? 'selected' : ''}>ICMP</option>
              </select>
            </div>

            <button id="executeQuery" class="btn btn-primary" ${isLoading ? 'disabled' : ''}>
              ${isLoading ? '実行中...' : 'クエリ実行'}
            </button>
          </div>
        `;

      case 'bulk-reachability':
        return `
          <div class="query-form">
            <h4>一括到達性テスト</h4>
            <p class="form-description">全ノードから指定した宛先への到達可能性を一括テストします</p>

            <div class="form-group">
              <label for="bulkDstIp">宛先IPアドレス *</label>
              <input type="text" id="bulkDstIp" class="form-control" placeholder="8.8.8.8" value="${bulkReachabilityFormValues.dstIp}" required>
              <small>DNSサーバやNTPサーバなど、全ノードから到達性を確認したいIPアドレス</small>
            </div>

            <div class="form-group">
              <label for="bulkProtocol">プロトコル</label>
              <select id="bulkProtocol" class="form-control">
                <option value="" ${bulkReachabilityFormValues.protocol === '' ? 'selected' : ''}>すべて</option>
                <option value="ICMP" ${bulkReachabilityFormValues.protocol === 'ICMP' ? 'selected' : ''}>ICMP</option>
                <option value="TCP" ${bulkReachabilityFormValues.protocol === 'TCP' ? 'selected' : ''}>TCP</option>
                <option value="UDP" ${bulkReachabilityFormValues.protocol === 'UDP' ? 'selected' : ''}>UDP</option>
              </select>
            </div>

            <div class="form-group" id="bulkDstPortGroup" style="display: ${bulkReachabilityFormValues.protocol === 'TCP' || bulkReachabilityFormValues.protocol === 'UDP' ? 'block' : 'none'}">
              <label for="bulkDstPort">宛先ポート番号</label>
              <input type="number" id="bulkDstPort" class="form-control" placeholder="53" min="1" max="65535" value="${bulkReachabilityFormValues.dstPort}">
            </div>

            <div class="form-group">
              <label for="maxParallel">最大並列数</label>
              <input type="number" id="maxParallel" class="form-control" placeholder="10" min="1" max="50" value="${bulkReachabilityFormValues.maxParallel}">
              <small>同時に実行するクエリ数（1-50、デフォルト: 10）</small>
            </div>

            <button id="executeQuery" class="btn btn-primary" ${isLoading ? 'disabled' : ''}>
              ${isLoading ? '実行中...' : '全ノードからテスト'}
            </button>
          </div>
        `;

      case 'routing':
        return `
          <div class="query-form">
            <h4>ルーティングテーブル照会</h4>
            <p class="form-description">ルーティングテーブルエントリを検査します</p>

            <div class="form-group">
              <label for="nodes">ノードフィルタ（任意）</label>
              <input type="text" id="nodes" class="form-control" placeholder="router1, router2" value="${routingFormValues.nodesInput}">
              <small>カンマ区切りでノード名を指定。空欄の場合は全ノード。</small>
            </div>

            <div class="form-group">
              <label for="networkFilter">ネットワークプレフィックスフィルタ（任意）</label>
              <input type="text" id="networkFilter" class="form-control" placeholder="10.0.0.0/8" value="${routingFormValues.networkFilter}">
              <small>CIDR表記（例: 10.0.0.0/8）</small>
            </div>

            <button id="executeQuery" class="btn btn-primary" ${isLoading ? 'disabled' : ''}>
              ${isLoading ? '実行中...' : 'クエリ実行'}
            </button>
          </div>
        `;

      default:
        return '<p>Select a query type</p>';
    }
  }

  /**
   * Render verification results.
   */
  function renderResults() {
    if (queryHistory.length === 0) {
      return `
        <div class="empty-state">
          <p>まだクエリが実行されていません。</p>
          <p>上のフォームに入力して「クエリ実行」をクリックして検証を実行してください。</p>
        </div>
      `;
    }

    const latestResult = queryHistory[0];

    if (latestResult.status === 'FAILED') {
      return `
        <div class="verification-result error">
          <div class="result-header">
            <h4>クエリ失敗</h4>
            <span class="execution-time">${latestResult.execution_time_ms}ms</span>
          </div>
          <div class="error-message">
            <strong>エラー:</strong> ${latestResult.error_message || '不明なエラー'}
          </div>
        </div>
      `;
    }

    return `
      <div class="verification-result success">
        <div class="result-header">
          <h4>${getQueryTypeLabel(latestResult.query_type)}結果</h4>
          <span class="execution-time">${latestResult.execution_time_ms}ms</span>
        </div>
        <div class="result-content">
          ${renderResultContent(latestResult)}
        </div>
      </div>
    `;
  }

  /**
   * Render result content based on query type.
   */
  function renderResultContent(result) {
    switch (result.query_type) {
      case 'reachability':
        return renderReachabilityResults(result);
      case 'bulk-reachability':
        return renderBulkReachabilityResults(result);
      case 'acl':
        return renderACLResults(result);
      case 'routing':
        return renderRoutingResults(result);
      default:
        return '<p>Unknown query type</p>';
    }
  }

  /**
   * Render bulk reachability results.
   */
  function renderBulkReachabilityResults(result) {
    if (!result.results || result.results.length === 0) {
      return '<p class="no-results">テスト結果がありません。</p>';
    }

    const { total_nodes, reachable_count, unreachable_count, error_count } = result;

    function getStatusDisplay(status) {
      switch (status) {
        case 'REACHABLE':
          return { icon: '✓', class: 'status-reachable', label: '到達可能' };
        case 'UNREACHABLE':
          return { icon: '✗', class: 'status-unreachable', label: '到達不可' };
        case 'ERROR':
          return { icon: '!', class: 'status-error', label: 'エラー' };
        default:
          return { icon: '?', class: 'status-unknown', label: '不明' };
      }
    }

    let html = `
      <div class="bulk-reachability-results">
        <div class="bulk-summary">
          <div class="summary-stats">
            <span class="stat-item">テスト対象: <strong>${total_nodes}</strong>ノード</span>
            <span class="stat-item stat-reachable">到達可能: <strong>${reachable_count}</strong></span>
            <span class="stat-item stat-unreachable">到達不可: <strong>${unreachable_count}</strong></span>
            <span class="stat-item stat-error">エラー: <strong>${error_count}</strong></span>
          </div>
        </div>
        <div class="bulk-results-list">
          <table class="results-table">
            <thead>
              <tr>
                <th>ノード</th>
                <th>ステータス</th>
                <th>理由</th>
              </tr>
            </thead>
            <tbody>
    `;

    result.results.forEach((r, index) => {
      const statusDisplay = getStatusDisplay(r.status);
      html += `
        <tr class="result-row ${statusDisplay.class}" data-index="${index}">
          <td class="node-name">${r.node}</td>
          <td class="result-status">
            <span class="status-badge ${statusDisplay.class}">${statusDisplay.icon} ${statusDisplay.label}</span>
          </td>
          <td class="failure-reason">${r.failure_reason || r.disposition || '-'}</td>
        </tr>
      `;
    });

    html += `
            </tbody>
          </table>
        </div>
      </div>
    `;

    return html;
  }

  /**
   * Render reachability flow traces.
   */
  function renderReachabilityResults(result) {
    if (!result.flow_traces || result.flow_traces.length === 0) {
      return '<p class="no-results">フロートレースが見つかりません。トラフィックがブロックされているか到達不可能です。</p>';
    }

    let html = '';
    result.flow_traces.forEach((trace, index) => {
      const isSelected = selectedFlowTraceIndex === index;
      html += `
        <div class="flow-trace ${isSelected ? 'selected' : ''}" data-trace-index="${index}">
          <div class="flow-disposition ${trace.disposition.toLowerCase()}">
            <strong>経路 ${index + 1}:</strong> ${trace.disposition}
          </div>
          ${renderFlowHops(trace.hops)}
        </div>
      `;
    });

    return html;
  }

  /**
   * Render flow trace hops.
   */
  function renderFlowHops(hops) {
    if (!hops || hops.length === 0) {
      return '<p class="no-hops">ホップ情報がありません</p>';
    }

    let html = '<div class="flow-hops">';
    hops.forEach((hop, index) => {
      html += `
        <div class="flow-hop">
          <span class="hop-number">${index + 1}</span>
          <span class="hop-node">${hop.node}</span>
          <span class="hop-action">${hop.action}</span>
          ${hop.interface_in ? `<span class="hop-interface">入: ${hop.interface_in}</span>` : ''}
          ${hop.interface_out ? `<span class="hop-interface">出: ${hop.interface_out}</span>` : ''}
        </div>
      `;
    });
    html += '</div>';

    return html;
  }

  /**
   * Render ACL match results.
   */
  function renderACLResults(result) {
    if (!result.acl_results || result.acl_results.length === 0) {
      return '<p class="no-results">ACLマッチが見つかりません。</p>';
    }

    let html = '<div class="acl-results">';
    result.acl_results.forEach((aclResult, index) => {
      html += `
        <div class="acl-result">
          <div class="acl-header">
            <strong>マッチ ${index + 1}:</strong> ${aclResult.node} - ${aclResult.filter_name}
          </div>
          <div class="acl-details">
            <span class="acl-action ${aclResult.action.toLowerCase()}">${aclResult.action}</span>
            ${aclResult.line_number !== null ? `<span class="acl-line">行 ${aclResult.line_number}</span>` : ''}
          </div>
          ${aclResult.line_content ? `<div class="acl-line-content"><code>${aclResult.line_content}</code></div>` : ''}
        </div>
      `;
    });
    html += '</div>';

    return html;
  }

  /**
   * Render routing table entries.
   */
  function renderRoutingResults(result) {
    if (!result.route_entries || result.route_entries.length === 0) {
      return '<p class="no-results">ルーティングエントリが見つかりません。</p>';
    }

    let html = `
      <div class="routing-results">
        <table class="routing-table">
          <thead>
            <tr>
              <th>ノード</th>
              <th>ネットワーク</th>
              <th>ネクストホップ</th>
              <th>プロトコル</th>
              <th>AD</th>
              <th>メトリック</th>
              <th>インターフェース</th>
            </tr>
          </thead>
          <tbody>
    `;

    result.route_entries.forEach(route => {
      html += `
        <tr>
          <td>${route.node}</td>
          <td>${route.network}</td>
          <td>${route.next_hop || '-'}</td>
          <td><span class="protocol-badge">${route.protocol}</span></td>
          <td>${route.admin_distance !== null ? route.admin_distance : '-'}</td>
          <td>${route.metric !== null ? route.metric : '-'}</td>
          <td>${route.interface || '-'}</td>
        </tr>
      `;
    });

    html += `
          </tbody>
        </table>
      </div>
    `;

    return html;
  }

  /**
   * Render query history.
   */
  function renderQueryHistory() {
    if (queryHistory.length === 0) {
      return '';
    }

    let html = `
      <div class="query-history">
        <h4>最近のクエリ</h4>
        <div class="history-list">
    `;

    queryHistory.slice(0, 5).forEach((query, index) => {
      html += `
        <div class="history-item ${index === 0 ? 'active' : ''}">
          <span class="history-type">${getQueryTypeLabel(query.query_type)}</span>
          <span class="history-status ${query.status.toLowerCase()}">${query.status}</span>
          <span class="history-time">${query.execution_time_ms}ms</span>
        </div>
      `;
    });

    html += `
        </div>
      </div>
    `;

    return html;
  }

  /**
   * Get query type label.
   */
  function getQueryTypeLabel(type) {
    const labels = {
      'reachability': '到達性分析',
      'bulk-reachability': '一括到達性',
      'acl': 'ACLテスト',
      'routing': 'ルーティング'
    };
    return labels[type] || type;
  }

  /**
   * Save current form values before re-rendering.
   * This preserves user selections during render cycles.
   */
  function saveCurrentFormValues() {
    if (currentQueryType === 'reachability') {
      const srcNodeEl = container.querySelector('#srcNode');
      const dstIpEl = container.querySelector('#dstIp');
      const dstNodeEl = container.querySelector('#dstNode');
      const dstNodeIpEl = container.querySelector('#dstNodeIp');
      const protocolEl = container.querySelector('#protocol');
      const dstPortEl = container.querySelector('#dstPort');

      if (srcNodeEl) reachabilityFormValues.srcNode = srcNodeEl.value.trim();
      if (dstIpEl) reachabilityFormValues.dstIp = dstIpEl.value.trim();
      if (dstNodeEl) reachabilityFormValues.dstNode = dstNodeEl.value.trim();
      if (dstNodeIpEl) reachabilityFormValues.dstNodeIp = dstNodeIpEl.value.trim();
      if (protocolEl) reachabilityFormValues.protocol = protocolEl.value;
      if (dstPortEl) reachabilityFormValues.dstPort = dstPortEl.value.trim();
    } else if (currentQueryType === 'acl') {
      const filterNameEl = container.querySelector('#filterName');
      const srcIpEl = container.querySelector('#srcIp');
      const dstIpEl = container.querySelector('#dstIp');
      const protocolEl = container.querySelector('#protocol');

      if (filterNameEl) aclFormValues.filterName = filterNameEl.value.trim();
      if (srcIpEl) aclFormValues.srcIp = srcIpEl.value.trim();
      if (dstIpEl) aclFormValues.dstIp = dstIpEl.value.trim();
      if (protocolEl) aclFormValues.protocol = protocolEl.value;
    } else if (currentQueryType === 'routing') {
      const nodesEl = container.querySelector('#nodes');
      const networkFilterEl = container.querySelector('#networkFilter');

      if (nodesEl) routingFormValues.nodesInput = nodesEl.value.trim();
      if (networkFilterEl) routingFormValues.networkFilter = networkFilterEl.value.trim();
    } else if (currentQueryType === 'bulk-reachability') {
      const bulkDstIpEl = container.querySelector('#bulkDstIp');
      const bulkProtocolEl = container.querySelector('#bulkProtocol');
      const bulkDstPortEl = container.querySelector('#bulkDstPort');
      const maxParallelEl = container.querySelector('#maxParallel');

      if (bulkDstIpEl) bulkReachabilityFormValues.dstIp = bulkDstIpEl.value.trim();
      if (bulkProtocolEl) bulkReachabilityFormValues.protocol = bulkProtocolEl.value;
      if (bulkDstPortEl) bulkReachabilityFormValues.dstPort = bulkDstPortEl.value.trim();
      if (maxParallelEl) bulkReachabilityFormValues.maxParallel = maxParallelEl.value.trim();
    }
  }

  /**
   * Attach event listeners.
   */
  function attachEventListeners() {
    // Query type buttons
    container.querySelectorAll('.query-type-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        saveCurrentFormValues();
        currentQueryType = btn.dataset.type;
        render();
      });
    });

    // Destination mode radio buttons (for reachability)
    container.querySelectorAll('input[name="dstMode"]').forEach(radio => {
      radio.addEventListener('change', (event) => {
        saveCurrentFormValues();
        destinationMode = event.target.value;
        // Clear IP addresses when switching modes
        dstNodeIpAddresses = [];
        reachabilityFormValues.dstNodeIp = '';
        render();
      });
    });

    // Source node selection (for reachability)
    const srcNodeSelect = container.querySelector('#srcNode');
    if (srcNodeSelect) {
      srcNodeSelect.addEventListener('change', (event) => {
        reachabilityFormValues.srcNode = event.target.value;
      });
    }

    // Destination node selection (for reachability)
    const dstNodeSelect = container.querySelector('#dstNode');
    if (dstNodeSelect) {
      dstNodeSelect.addEventListener('change', handleDstNodeChange);
    }

    // Protocol selection (for reachability) - show/hide port field
    const protocolSelect = container.querySelector('#protocol');
    if (protocolSelect) {
      protocolSelect.addEventListener('change', (event) => {
        reachabilityFormValues.protocol = event.target.value;
        const dstPortGroup = container.querySelector('#dstPortGroup');
        if (dstPortGroup) {
          dstPortGroup.style.display = (event.target.value === 'TCP' || event.target.value === 'UDP') ? 'block' : 'none';
        }
      });
    }

    // Protocol selection (for bulk reachability) - show/hide port field
    const bulkProtocolSelect = container.querySelector('#bulkProtocol');
    if (bulkProtocolSelect) {
      bulkProtocolSelect.addEventListener('change', (event) => {
        bulkReachabilityFormValues.protocol = event.target.value;
        const bulkDstPortGroup = container.querySelector('#bulkDstPortGroup');
        if (bulkDstPortGroup) {
          bulkDstPortGroup.style.display = (event.target.value === 'TCP' || event.target.value === 'UDP') ? 'block' : 'none';
        }
      });
    }

    // Execute query button
    const executeBtn = container.querySelector('#executeQuery');
    if (executeBtn) {
      executeBtn.addEventListener('click', handleExecuteQuery);
    }

    // Flow trace click handler for path highlighting
    container.querySelectorAll('.flow-trace').forEach(traceEl => {
      traceEl.addEventListener('click', handleFlowTraceClick);
    });
  }

  /**
   * Handle destination node selection change.
   * Fetches IP addresses for the selected node.
   */
  async function handleDstNodeChange(event) {
    const selectedNode = event.target.value;

    // Save selected node to form values
    reachabilityFormValues.dstNode = selectedNode;

    if (!selectedNode) {
      // Clear IP addresses if no node selected
      dstNodeIpAddresses = [];
      reachabilityFormValues.dstNodeIp = '';
      saveCurrentFormValues();
      render();
      return;
    }

    // Fetch IP addresses for selected node
    isLoadingDstNodeIps = true;
    dstNodeIpAddresses = [];
    reachabilityFormValues.dstNodeIp = '';
    saveCurrentFormValues();
    render();

    try {
      const nodeDetails = await topologyService.fetchNodeDetails(selectedNode, snapshotName, networkName);

      // Extract all IP addresses from node's interfaces
      const ipAddresses = [];
      if (nodeDetails.interfaces && nodeDetails.interfaces.length > 0) {
        for (const iface of nodeDetails.interfaces) {
          if (iface.ip_addresses && Array.isArray(iface.ip_addresses) && iface.ip_addresses.length > 0) {
            // Add all IP addresses from this interface
            for (const ip of iface.ip_addresses) {
              if (ip && ip !== 'N/A') {
                // Extract IP from CIDR notation (e.g., "10.0.0.1/24" -> "10.0.0.1")
                const ipOnly = ip.split('/')[0];
                if (ipOnly && !ipAddresses.includes(ipOnly)) {
                  ipAddresses.push(ipOnly);
                }
              }
            }
          }
        }
      }

      dstNodeIpAddresses = ipAddresses;

      // Auto-select first IP if available
      if (ipAddresses.length > 0) {
        reachabilityFormValues.dstNodeIp = ipAddresses[0];
      }

      console.log(`[VerificationPanel] Found ${ipAddresses.length} IP addresses for node ${selectedNode}:`, ipAddresses);
    } catch (error) {
      console.error('[VerificationPanel] Failed to fetch node IP addresses:', error);
      alert(`ノードのIPアドレス取得に失敗しました: ${error.message}`);
    } finally {
      isLoadingDstNodeIps = false;
      saveCurrentFormValues();
      render();
    }
  }

  /**
   * Handle flow trace click for path highlighting.
   */
  function handleFlowTraceClick(event) {
    const traceEl = event.currentTarget;
    const traceIndex = parseInt(traceEl.dataset.traceIndex, 10);

    console.log('[VerificationPanel] Flow trace clicked, index:', traceIndex);

    // Toggle selection
    if (selectedFlowTraceIndex === traceIndex) {
      // Deselect
      console.log('[VerificationPanel] Deselecting trace');
      selectedFlowTraceIndex = null;
      if (onFlowTraceSelect) {
        onFlowTraceSelect(null);
      }
    } else {
      // Select
      selectedFlowTraceIndex = traceIndex;

      // Get the trace data
      const latestResult = queryHistory[0];
      if (latestResult && latestResult.flow_traces && latestResult.flow_traces[traceIndex]) {
        const trace = latestResult.flow_traces[traceIndex];
        console.log('[VerificationPanel] Selected trace:', trace);
        console.log('[VerificationPanel] Trace hops:', trace.hops);
        if (onFlowTraceSelect) {
          onFlowTraceSelect(trace);
        }
      }
    }

    // Re-render to update selection state
    saveCurrentFormValues();
    render();
  }

  /**
   * Handle query execution.
   */
  async function handleExecuteQuery() {
    if (isLoading) return;

    // CRITICAL: Extract form values BEFORE calling render()
    // render() destroys the form, so we must read values first
    let formData = null;

    switch (currentQueryType) {
      case 'reachability':
        const srcNode = container.querySelector('#srcNode')?.value.trim() || '';

        let dstIp = '';
        let dstNode = '';
        let dstNodeIp = '';

        if (destinationMode === 'ip') {
          dstIp = container.querySelector('#dstIp')?.value.trim() || '';
        } else {
          // Node mode: get destination node and selected IP
          dstNode = container.querySelector('#dstNode')?.value.trim() || '';
          dstNodeIp = container.querySelector('#dstNodeIp')?.value.trim() || '';
        }

        // Get protocol and port
        const reachProtocol = container.querySelector('#protocol')?.value || '';
        const reachDstPort = container.querySelector('#dstPort')?.value.trim() || '';

        // Save form values for preservation
        reachabilityFormValues = {
          srcNode,
          dstIp,
          dstNode,
          dstNodeIp,
          protocol: reachProtocol,
          dstPort: reachDstPort
        };

        formData = {
          srcNode,
          dstIp,
          dstNode,
          dstNodeIp,
          destinationMode,
          protocol: reachProtocol || null,
          dstPort: reachDstPort ? parseInt(reachDstPort, 10) : null
        };
        break;
      case 'acl':
        const filterName = container.querySelector('#filterName')?.value.trim() || '';
        const aclSrcIp = container.querySelector('#srcIp')?.value.trim() || '';
        const aclDstIp = container.querySelector('#dstIp')?.value.trim() || '';
        const protocol = container.querySelector('#protocol')?.value || '';

        // Save form values for preservation
        aclFormValues = {
          filterName,
          srcIp: aclSrcIp,
          dstIp: aclDstIp,
          protocol
        };

        formData = {
          filterName,
          srcIp: aclSrcIp,
          dstIp: aclDstIp,
          protocol: protocol || null
        };
        break;
      case 'routing':
        const nodesInput = container.querySelector('#nodes')?.value.trim() || '';
        const networkFilter = container.querySelector('#networkFilter')?.value.trim() || '';

        // Save form values for preservation
        routingFormValues = {
          nodesInput,
          networkFilter
        };

        formData = {
          nodesInput,
          networkFilter: networkFilter || null
        };
        break;
      case 'bulk-reachability':
        const bulkDstIp = container.querySelector('#bulkDstIp')?.value.trim() || '';
        const bulkProtocol = container.querySelector('#bulkProtocol')?.value || '';
        const bulkDstPort = container.querySelector('#bulkDstPort')?.value.trim() || '';
        const maxParallel = container.querySelector('#maxParallel')?.value.trim() || '10';

        // Save form values for preservation
        bulkReachabilityFormValues = {
          dstIp: bulkDstIp,
          protocol: bulkProtocol,
          dstPort: bulkDstPort,
          maxParallel
        };

        formData = {
          dstIp: bulkDstIp,
          protocol: bulkProtocol || null,
          dstPort: bulkDstPort ? parseInt(bulkDstPort, 10) : null,
          maxParallel: parseInt(maxParallel, 10)
        };
        break;
    }

    try {
      isLoading = true;
      render();

      let result;

      switch (currentQueryType) {
        case 'reachability':
          result = await executeReachabilityQuery(formData);
          break;
        case 'bulk-reachability':
          result = await executeBulkReachabilityQuery(formData);
          break;
        case 'acl':
          result = await executeACLQuery(formData);
          break;
        case 'routing':
          result = await executeRoutingQuery(formData);
          break;
        default:
          throw new Error('Unknown query type');
      }

      // Ensure result has query_type and status for rendering
      if (!result.query_type) {
        result.query_type = currentQueryType;
      }
      if (!result.status) {
        result.status = 'SUCCESS';
      }

      // Add to history
      queryHistory.unshift(result);
      if (queryHistory.length > 10) {
        queryHistory = queryHistory.slice(0, 10);
      }

    } catch (error) {
      console.error('Query execution failed:', error);
      alert(`Query failed: ${error.message}`);

    } finally {
      isLoading = false;
      render();
    }
  }

  /**
   * Execute reachability query.
   *
   * @param {Object} formData - Form data extracted before render
   * @param {string} formData.srcNode - Source node hostname
   * @param {string} formData.dstIp - Destination IP address (when mode is 'ip')
   * @param {string} formData.dstNode - Destination node hostname (when mode is 'node')
   * @param {string} formData.dstNodeIp - Selected destination IP (when mode is 'node')
   * @param {string} formData.destinationMode - 'ip' or 'node'
   */
  async function executeReachabilityQuery(formData) {
    const { srcNode, destinationMode, dstNode, dstNodeIp, protocol, dstPort } = formData;
    let { dstIp } = formData;

    if (!srcNode) {
      throw new Error('送信元ノードは必須です');
    }

    // If destination mode is 'node', use the selected IP address
    if (destinationMode === 'node') {
      if (!dstNode) {
        throw new Error('宛先ノードは必須です');
      }
      if (!dstNodeIp) {
        throw new Error('宛先IPアドレスを選択してください');
      }
      dstIp = dstNodeIp;
      console.log(`[VerificationPanel] Using selected destination IP ${dstIp} from node ${dstNode}`);
    }

    if (!dstIp) {
      throw new Error('宛先IPアドレスは必須です');
    }

    // Use protocol-specific reachability API
    return await verificationService.verifyProtocolReachability(
      snapshotName,
      srcNode,
      dstIp,
      networkName,
      protocol,
      dstPort,
      null  // src_port
    );
  }

  /**
   * Execute bulk reachability query.
   *
   * @param {Object} formData - Form data extracted before render
   * @param {string} formData.dstIp - Destination IP address
   * @param {string|null} formData.protocol - Protocol (ICMP/TCP/UDP)
   * @param {number|null} formData.dstPort - Destination port
   * @param {number} formData.maxParallel - Maximum parallel queries
   */
  async function executeBulkReachabilityQuery(formData) {
    const { dstIp, protocol, dstPort, maxParallel } = formData;

    if (!dstIp) {
      throw new Error('宛先IPアドレスは必須です');
    }

    return await verificationService.verifyBulkReachability(
      snapshotName,
      dstIp,
      networkName,
      protocol,
      dstPort,
      maxParallel
    );
  }

  /**
   * Execute ACL query.
   *
   * @param {Object} formData - Form data extracted before render
   * @param {string} formData.filterName - ACL/filter name
   * @param {string} formData.srcIp - Source IP address
   * @param {string} formData.dstIp - Destination IP address
   * @param {string|null} formData.protocol - Optional protocol
   */
  async function executeACLQuery(formData) {
    const { filterName, srcIp, dstIp, protocol } = formData;

    if (!filterName || !srcIp || !dstIp) {
      throw new Error('Filter name, Source IP, and Destination IP are required');
    }

    return await verificationService.verifyACL(
      snapshotName,
      filterName,
      srcIp,
      dstIp,
      networkName,
      protocol
    );
  }

  /**
   * Execute routing query.
   *
   * @param {Object} formData - Form data extracted before render
   * @param {string} formData.nodesInput - Comma-separated node names
   * @param {string|null} formData.networkFilter - Optional network prefix filter
   */
  async function executeRoutingQuery(formData) {
    const { nodesInput, networkFilter } = formData;

    const nodes = nodesInput
      ? nodesInput.split(',').map(n => n.trim()).filter(n => n.length > 0)
      : null;

    return await verificationService.verifyRouting(
      snapshotName,
      networkName,
      nodes,
      networkFilter
    );
  }

  /**
   * Load node list from topology API.
   */
  async function loadNodeList() {
    try {
      const topology = await topologyService.getTopology(snapshotName, networkName);
      nodeList = topology.nodes || [];
      console.log('[VerificationPanel] Loaded node list:', nodeList.length, 'nodes');
    } catch (error) {
      console.error('[VerificationPanel] Failed to load node list:', error);
      nodeList = [];
    }
  }

  /**
   * Initialize the component.
   */
  async function init() {
    await loadNodeList();
    render();
  }

  /**
   * Refresh the panel.
   */
  function refresh() {
    render();
  }

  /**
   * Destroy the component.
   */
  function destroy() {
    container.innerHTML = '';
  }

  // Initial render
  init();

  // Return public API
  return {
    refresh,
    destroy
  };
}
