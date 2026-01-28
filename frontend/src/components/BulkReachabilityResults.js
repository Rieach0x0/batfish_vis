/**
 * Bulk Reachability Results Component.
 *
 * Displays results of bulk reachability testing from all nodes
 * to a specified destination.
 */

/**
 * Create bulk reachability results component.
 *
 * @param {HTMLElement} container - Container element
 * @param {Object} result - BulkReachabilityResult from API
 * @param {Function} onNodeClick - Callback when node is clicked for details
 * @returns {Object} Component API
 */
export function createBulkReachabilityResults(container, result, onNodeClick = null) {

  /**
   * Get status icon and class.
   */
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

  /**
   * Render the component.
   */
  function render() {
    if (!result) {
      container.innerHTML = '<p class="no-results">結果がありません</p>';
      return;
    }

    const { total_nodes, reachable_count, unreachable_count, error_count, execution_time_ms, results } = result;

    container.innerHTML = `
      <div class="bulk-reachability-results">
        <div class="bulk-summary">
          <h4>一括到達性テスト結果</h4>
          <div class="summary-stats">
            <div class="stat-item">
              <span class="stat-label">テスト対象</span>
              <span class="stat-value">${total_nodes}ノード</span>
            </div>
            <div class="stat-item stat-reachable">
              <span class="stat-label">到達可能</span>
              <span class="stat-value">${reachable_count}</span>
            </div>
            <div class="stat-item stat-unreachable">
              <span class="stat-label">到達不可</span>
              <span class="stat-value">${unreachable_count}</span>
            </div>
            <div class="stat-item stat-error">
              <span class="stat-label">エラー</span>
              <span class="stat-value">${error_count}</span>
            </div>
            <div class="stat-item">
              <span class="stat-label">実行時間</span>
              <span class="stat-value">${execution_time_ms}ms</span>
            </div>
          </div>
        </div>

        <div class="bulk-results-list">
          <table class="results-table">
            <thead>
              <tr>
                <th>ノード</th>
                <th>ステータス</th>
                <th>理由</th>
                <th>ブロックACL</th>
                <th>詳細</th>
              </tr>
            </thead>
            <tbody>
              ${results.map((r, index) => {
                const statusDisplay = getStatusDisplay(r.status);
                return `
                  <tr class="result-row ${statusDisplay.class}" data-index="${index}">
                    <td class="node-name">${r.node}</td>
                    <td class="result-status">
                      <span class="status-icon ${statusDisplay.class}">${statusDisplay.icon}</span>
                      ${statusDisplay.label}
                    </td>
                    <td class="failure-reason">${r.failure_reason || r.disposition || '-'}</td>
                    <td class="blocking-acl">${r.blocking_acl || '-'}</td>
                    <td class="detail-action">
                      ${r.flow_trace ? '<button class="btn-detail" data-index="' + index + '">トレース表示</button>' : '-'}
                    </td>
                  </tr>
                `;
              }).join('')}
            </tbody>
          </table>
        </div>
      </div>

      <style>
        .bulk-reachability-results {
          padding: 1rem;
        }

        .bulk-summary {
          margin-bottom: 1.5rem;
          padding: 1rem;
          background: #f8f9fa;
          border-radius: 8px;
        }

        .bulk-summary h4 {
          margin: 0 0 1rem 0;
          color: #333;
        }

        .summary-stats {
          display: flex;
          flex-wrap: wrap;
          gap: 1rem;
        }

        .stat-item {
          padding: 0.5rem 1rem;
          background: white;
          border-radius: 4px;
          border: 1px solid #ddd;
        }

        .stat-item .stat-label {
          display: block;
          font-size: 0.75rem;
          color: #666;
        }

        .stat-item .stat-value {
          display: block;
          font-size: 1.25rem;
          font-weight: bold;
          color: #333;
        }

        .stat-reachable .stat-value { color: #28a745; }
        .stat-unreachable .stat-value { color: #dc3545; }
        .stat-error .stat-value { color: #ffc107; }

        .results-table {
          width: 100%;
          border-collapse: collapse;
          font-size: 0.875rem;
        }

        .results-table th,
        .results-table td {
          padding: 0.75rem;
          text-align: left;
          border-bottom: 1px solid #ddd;
        }

        .results-table th {
          background: #f8f9fa;
          font-weight: 600;
          color: #333;
        }

        .result-row:hover {
          background: #f8f9fa;
        }

        .status-icon {
          display: inline-block;
          width: 20px;
          height: 20px;
          line-height: 20px;
          text-align: center;
          border-radius: 50%;
          margin-right: 0.5rem;
          font-weight: bold;
        }

        .status-reachable .status-icon {
          background: #d4edda;
          color: #155724;
        }

        .status-unreachable .status-icon {
          background: #f8d7da;
          color: #721c24;
        }

        .status-error .status-icon {
          background: #fff3cd;
          color: #856404;
        }

        .btn-detail {
          padding: 0.25rem 0.5rem;
          font-size: 0.75rem;
          background: #007bff;
          color: white;
          border: none;
          border-radius: 4px;
          cursor: pointer;
        }

        .btn-detail:hover {
          background: #0056b3;
        }
      </style>
    `;

    attachEventListeners();
  }

  /**
   * Attach event listeners.
   */
  function attachEventListeners() {
    // Detail button clicks
    container.querySelectorAll('.btn-detail').forEach(btn => {
      btn.addEventListener('click', (event) => {
        const index = parseInt(event.target.dataset.index, 10);
        if (onNodeClick && result.results[index]) {
          onNodeClick(result.results[index]);
        }
      });
    });

    // Row clicks for node selection
    container.querySelectorAll('.result-row').forEach(row => {
      row.addEventListener('click', (event) => {
        // Don't trigger if clicking on button
        if (event.target.tagName === 'BUTTON') return;

        const index = parseInt(row.dataset.index, 10);
        if (onNodeClick && result.results[index]) {
          onNodeClick(result.results[index]);
        }
      });
    });
  }

  /**
   * Update results.
   */
  function update(newResult) {
    result = newResult;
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
    update,
    destroy
  };
}
