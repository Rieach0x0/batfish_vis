/**
 * ACL Analysis Panel Component.
 *
 * Provides UI for ACL analysis features:
 * - Unreachable rule detection
 * - ACL diff between snapshots
 */

import verificationService from '../services/verificationService.js';

/**
 * Create ACL analysis panel component.
 *
 * @param {HTMLElement} container - Container element
 * @param {string} snapshotName - Active snapshot name
 * @param {string} networkName - Network name
 * @param {Array<string>} availableSnapshots - List of available snapshots for diff
 * @returns {Object} Component API
 */
export function createACLAnalysisPanel(container, snapshotName, networkName = 'default', availableSnapshots = []) {
  let currentTab = 'unreachable'; // 'unreachable' or 'diff'
  let isLoading = false;
  let unreachableResult = null;
  let diffResult = null;
  let selectedShadowedRule = null;

  // Form values
  let unreachableFormValues = {
    filterPattern: '/.*/',
    nodes: ''
  };

  let diffFormValues = {
    snapshotBefore: '',
    snapshotAfter: snapshotName,
    filterPattern: ''
  };

  /**
   * Render the panel.
   */
  function render() {
    container.innerHTML = `
      <div class="acl-analysis-panel">
        <div class="panel-header">
          <h3>ACL分析</h3>
          <div class="tab-selector">
            <button class="tab-btn ${currentTab === 'unreachable' ? 'active' : ''}" data-tab="unreachable">
              到達不能ルール検出
            </button>
            <button class="tab-btn ${currentTab === 'diff' ? 'active' : ''}" data-tab="diff">
              ACL差分比較
            </button>
          </div>
        </div>

        <div class="panel-content">
          ${currentTab === 'unreachable' ? renderUnreachableTab() : renderDiffTab()}
        </div>
      </div>
    `;

    attachEventListeners();
  }

  /**
   * Render unreachable rules tab.
   */
  function renderUnreachableTab() {
    return `
      <div class="unreachable-tab">
        <div class="form-section">
          <h4>到達不能（シャドウ）ルール検出</h4>
          <p class="description">他のルールによって決してマッチしないACLルールを検出します</p>

          <div class="form-group">
            <label for="filterPattern">フィルタパターン</label>
            <input type="text" id="filterPattern" class="form-control"
                   placeholder="/.*/" value="${unreachableFormValues.filterPattern}">
            <small>正規表現パターン（例: /ACL_.*/ でACL_から始まるフィルタを対象）</small>
          </div>

          <div class="form-group">
            <label for="targetNodes">対象ノード（任意）</label>
            <input type="text" id="targetNodes" class="form-control"
                   placeholder="router1, firewall1" value="${unreachableFormValues.nodes}">
            <small>カンマ区切り。空欄で全ノード対象</small>
          </div>

          <button id="detectUnreachable" class="btn btn-primary" ${isLoading ? 'disabled' : ''}>
            ${isLoading ? '分析中...' : '到達不能ルール検出'}
          </button>
        </div>

        <div class="result-section">
          ${renderUnreachableResult()}
        </div>
      </div>
    `;
  }

  /**
   * Render unreachable rules result.
   */
  function renderUnreachableResult() {
    if (!unreachableResult) {
      return '<div class="empty-state">検出結果がここに表示されます</div>';
    }

    const { total_rules_analyzed, unreachable_count, execution_time_ms, shadowed_rules } = unreachableResult;

    if (unreachable_count === 0) {
      return `
        <div class="result-success">
          <h4>到達不能ルールは検出されませんでした</h4>
          <p>分析したルール数: ${total_rules_analyzed}（${execution_time_ms}ms）</p>
        </div>
      `;
    }

    return `
      <div class="result-warning">
        <div class="result-summary">
          <h4>到達不能ルール: ${unreachable_count}件検出</h4>
          <p>分析したルール数: ${total_rules_analyzed}（${execution_time_ms}ms）</p>
        </div>
        <div class="shadowed-rules-list">
          <table class="rules-table">
            <thead>
              <tr>
                <th>ノード</th>
                <th>フィルタ名</th>
                <th>シャドウされたルール</th>
                <th>ブロックしているルール</th>
              </tr>
            </thead>
            <tbody>
              ${shadowed_rules.map((rule, index) => `
                <tr class="rule-row ${selectedShadowedRule === index ? 'selected' : ''}" data-index="${index}">
                  <td>${rule.node}</td>
                  <td>${rule.filter_name}</td>
                  <td>
                    <div class="rule-info">
                      <span class="line-number">行 ${rule.line_index}</span>
                      <code>${rule.line_content}</code>
                    </div>
                  </td>
                  <td>
                    <div class="rule-info blocking">
                      <span class="line-number">行 ${rule.blocking_line_index}</span>
                      <code>${rule.blocking_line_content}</code>
                    </div>
                  </td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  /**
   * Render diff tab.
   */
  function renderDiffTab() {
    const snapshotOptions = availableSnapshots.map(s =>
      `<option value="${s}" ${s === diffFormValues.snapshotBefore ? 'selected' : ''}>${s}</option>`
    ).join('');

    const snapshotOptionsAfter = availableSnapshots.map(s =>
      `<option value="${s}" ${s === diffFormValues.snapshotAfter ? 'selected' : ''}>${s}</option>`
    ).join('');

    return `
      <div class="diff-tab">
        <div class="form-section">
          <h4>ACL差分比較</h4>
          <p class="description">2つのスナップショット間でACL動作の変化を検出します</p>

          <div class="form-group">
            <label for="snapshotBefore">変更前スナップショット *</label>
            <select id="snapshotBefore" class="form-control" required>
              <option value="">-- 選択 --</option>
              ${snapshotOptions}
            </select>
          </div>

          <div class="form-group">
            <label for="snapshotAfter">変更後スナップショット *</label>
            <select id="snapshotAfter" class="form-control" required>
              <option value="">-- 選択 --</option>
              ${snapshotOptionsAfter}
            </select>
          </div>

          <div class="form-group">
            <label for="diffFilterPattern">フィルタパターン（任意）</label>
            <input type="text" id="diffFilterPattern" class="form-control"
                   placeholder="/.*/" value="${diffFormValues.filterPattern}">
          </div>

          <button id="runDiff" class="btn btn-primary" ${isLoading ? 'disabled' : ''}>
            ${isLoading ? '比較中...' : '差分分析'}
          </button>
        </div>

        <div class="result-section">
          ${renderDiffResult()}
        </div>
      </div>
    `;
  }

  /**
   * Render diff result.
   */
  function renderDiffResult() {
    if (!diffResult) {
      return '<div class="empty-state">差分結果がここに表示されます</div>';
    }

    const { total_changes, permit_to_deny, deny_to_permit, execution_time_ms, changes } = diffResult;

    if (total_changes === 0) {
      return `
        <div class="result-success">
          <h4>ACL動作に変化はありません</h4>
          <p>実行時間: ${execution_time_ms}ms</p>
        </div>
      `;
    }

    return `
      <div class="result-warning">
        <div class="result-summary">
          <h4>変更検出: ${total_changes}件</h4>
          <div class="change-stats">
            <span class="stat permit-to-deny">許可→拒否: ${permit_to_deny}件</span>
            <span class="stat deny-to-permit">拒否→許可: ${deny_to_permit}件</span>
          </div>
          <p>実行時間: ${execution_time_ms}ms</p>
        </div>
        <div class="changes-list">
          <table class="changes-table">
            <thead>
              <tr>
                <th>トラフィックパターン</th>
                <th>変更前</th>
                <th>変更後</th>
                <th>フィルタ</th>
              </tr>
            </thead>
            <tbody>
              ${changes.map(change => `
                <tr class="change-row ${change.action_before === 'PERMIT' ? 'permit-to-deny' : 'deny-to-permit'}">
                  <td><code>${change.traffic_pattern}</code></td>
                  <td><span class="action-badge ${change.action_before.toLowerCase()}">${change.action_before}</span></td>
                  <td><span class="action-badge ${change.action_after.toLowerCase()}">${change.action_after}</span></td>
                  <td>${change.filter_name}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  /**
   * Attach event listeners.
   */
  function attachEventListeners() {
    // Tab buttons
    container.querySelectorAll('.tab-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        currentTab = btn.dataset.tab;
        render();
      });
    });

    // Detect unreachable button
    const detectBtn = container.querySelector('#detectUnreachable');
    if (detectBtn) {
      detectBtn.addEventListener('click', handleDetectUnreachable);
    }

    // Run diff button
    const diffBtn = container.querySelector('#runDiff');
    if (diffBtn) {
      diffBtn.addEventListener('click', handleRunDiff);
    }

    // Rule row clicks
    container.querySelectorAll('.rule-row').forEach(row => {
      row.addEventListener('click', () => {
        selectedShadowedRule = parseInt(row.dataset.index, 10);
        render();
      });
    });
  }

  /**
   * Handle detect unreachable rules.
   */
  async function handleDetectUnreachable() {
    const filterPattern = container.querySelector('#filterPattern')?.value.trim() || '/.*/';
    const nodesInput = container.querySelector('#targetNodes')?.value.trim() || '';

    unreachableFormValues = { filterPattern, nodes: nodesInput };

    const nodes = nodesInput
      ? nodesInput.split(',').map(n => n.trim()).filter(n => n.length > 0)
      : null;

    try {
      isLoading = true;
      render();

      unreachableResult = await verificationService.detectACLUnreachableRules(
        snapshotName,
        networkName,
        filterPattern,
        nodes
      );
      unreachableResult.query_type = 'acl-unreachable';

    } catch (error) {
      console.error('Failed to detect unreachable rules:', error);
      alert(`検出に失敗しました: ${error.message}`);
    } finally {
      isLoading = false;
      render();
    }
  }

  /**
   * Handle run diff.
   */
  async function handleRunDiff() {
    const snapshotBefore = container.querySelector('#snapshotBefore')?.value || '';
    const snapshotAfter = container.querySelector('#snapshotAfter')?.value || '';
    const filterPattern = container.querySelector('#diffFilterPattern')?.value.trim() || null;

    if (!snapshotBefore || !snapshotAfter) {
      alert('変更前と変更後のスナップショットを選択してください');
      return;
    }

    diffFormValues = { snapshotBefore, snapshotAfter, filterPattern };

    try {
      isLoading = true;
      render();

      diffResult = await verificationService.compareACLBehavior(
        snapshotBefore,
        snapshotAfter,
        networkName,
        filterPattern
      );
      diffResult.query_type = 'acl-diff';

    } catch (error) {
      console.error('Failed to compare ACL behavior:', error);
      alert(`比較に失敗しました: ${error.message}`);
    } finally {
      isLoading = false;
      render();
    }
  }

  /**
   * Update available snapshots.
   */
  function updateSnapshots(snapshots) {
    availableSnapshots = snapshots;
    if (currentTab === 'diff') {
      render();
    }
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
    updateSnapshots,
    destroy
  };
}
