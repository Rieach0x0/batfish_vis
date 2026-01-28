/**
 * Config Validation Panel Component.
 *
 * Provides UI for pre-deployment configuration validation:
 * - Parse warnings
 * - Undefined references
 * - Unused structures
 * - Initialization issues
 */

import verificationService from '../services/verificationService.js';

/**
 * Create config validation panel component.
 *
 * @param {HTMLElement} container - Container element
 * @param {string} snapshotName - Active snapshot name
 * @param {string} networkName - Network name
 * @returns {Object} Component API
 */
export function createConfigValidationPanel(container, snapshotName, networkName = 'default') {
  let isLoading = false;
  let validationResult = null;
  let expandedCategories = new Set(['ERROR', 'WARNING']); // Expanded by default

  // Form values
  let formValues = {
    validationTypes: ['parse_warnings', 'init_issues', 'undefined_references', 'unused_structures']
  };

  const validationTypeLabels = {
    'parse_warnings': 'パース警告',
    'init_issues': '初期化問題',
    'undefined_references': '未定義参照',
    'unused_structures': '未使用構造'
  };

  const severityOrder = ['ERROR', 'WARNING', 'INFO'];
  const severityLabels = {
    'ERROR': 'エラー',
    'WARNING': '警告',
    'INFO': '情報'
  };

  /**
   * Render the panel.
   */
  function render() {
    container.innerHTML = `
      <div class="config-validation-panel">
        <div class="panel-header">
          <h3>設定検証</h3>
        </div>

        <div class="panel-content">
          <div class="form-section">
            <h4>設定ファイル検証</h4>
            <p class="description">コンフィグ投入前に設定ファイルの問題を検出します</p>

            <div class="form-group">
              <label>検証タイプ</label>
              <div class="checkbox-group">
                ${Object.entries(validationTypeLabels).map(([type, label]) => `
                  <label class="checkbox-label">
                    <input type="checkbox" name="validationType" value="${type}"
                           ${formValues.validationTypes.includes(type) ? 'checked' : ''}>
                    ${label}
                  </label>
                `).join('')}
              </div>
            </div>

            <button id="runValidation" class="btn btn-primary" ${isLoading ? 'disabled' : ''}>
              ${isLoading ? '検証中...' : '設定検証実行'}
            </button>
          </div>

          <div class="result-section">
            ${renderValidationResult()}
          </div>
        </div>
      </div>
    `;

    attachEventListeners();
  }

  /**
   * Render validation result.
   */
  function renderValidationResult() {
    if (!validationResult) {
      return '<div class="empty-state">検証結果がここに表示されます</div>';
    }

    const { total_issues, issues_by_severity, issues_by_category, issues, execution_time_ms } = validationResult;

    if (total_issues === 0) {
      return `
        <div class="result-success">
          <h4>問題は検出されませんでした</h4>
          <p>設定ファイルは検証に合格しました（${execution_time_ms}ms）</p>
        </div>
      `;
    }

    return `
      <div class="validation-result ${issues_by_severity?.ERROR > 0 ? 'result-error' : 'result-warning'}">
        <div class="result-summary">
          <h4>検出された問題: ${total_issues}件</h4>
          <div class="severity-stats">
            ${severityOrder.map(severity => {
              const count = issues_by_severity?.[severity] || 0;
              return count > 0 ? `
                <span class="severity-stat severity-${severity.toLowerCase()}">
                  ${severityLabels[severity]}: ${count}
                </span>
              ` : '';
            }).join('')}
          </div>
          <p>実行時間: ${execution_time_ms}ms</p>
        </div>

        <div class="issues-by-severity">
          ${severityOrder.map(severity => renderSeveritySection(severity, issues)).join('')}
        </div>
      </div>
    `;
  }

  /**
   * Render issues section grouped by severity.
   */
  function renderSeveritySection(severity, issues) {
    const severityIssues = issues?.filter(i => i.severity === severity) || [];
    if (severityIssues.length === 0) return '';

    const isExpanded = expandedCategories.has(severity);

    return `
      <div class="severity-section">
        <div class="severity-header ${isExpanded ? 'expanded' : ''}" data-severity="${severity}">
          <span class="toggle-icon">${isExpanded ? '▼' : '▶'}</span>
          <span class="severity-badge severity-${severity.toLowerCase()}">${severityLabels[severity]}</span>
          <span class="issue-count">${severityIssues.length}件</span>
        </div>
        <div class="severity-content" style="display: ${isExpanded ? 'block' : 'none'}">
          ${renderIssuesByCategory(severityIssues)}
        </div>
      </div>
    `;
  }

  /**
   * Render issues grouped by category.
   */
  function renderIssuesByCategory(issues) {
    // Group by category
    const byCategory = {};
    issues.forEach(issue => {
      const category = issue.category || 'OTHER';
      if (!byCategory[category]) {
        byCategory[category] = [];
      }
      byCategory[category].push(issue);
    });

    return Object.entries(byCategory).map(([category, categoryIssues]) => `
      <div class="category-section">
        <div class="category-header">${getCategoryLabel(category)} (${categoryIssues.length})</div>
        <div class="issues-list">
          ${categoryIssues.map(issue => renderIssueItem(issue)).join('')}
        </div>
      </div>
    `).join('');
  }

  /**
   * Get category display label.
   */
  function getCategoryLabel(category) {
    const labels = {
      'PARSE_WARNING': 'パース警告',
      'INIT_ISSUE': '初期化問題',
      'UNDEFINED_REFERENCE': '未定義参照',
      'UNUSED_STRUCTURE': '未使用構造',
      'OTHER': 'その他'
    };
    return labels[category] || category;
  }

  /**
   * Render single issue item.
   */
  function renderIssueItem(issue) {
    return `
      <div class="issue-item">
        <div class="issue-location">
          ${issue.node ? `<span class="issue-node">${issue.node}</span>` : ''}
          ${issue.file_name ? `<span class="issue-file">${issue.file_name}</span>` : ''}
          ${issue.line_number ? `<span class="issue-line">行 ${issue.line_number}</span>` : ''}
        </div>
        <div class="issue-message">${issue.message || issue.description || 'メッセージなし'}</div>
        ${issue.structure_name ? `<div class="issue-structure">構造: ${issue.structure_name}</div>` : ''}
        ${issue.structure_type ? `<div class="issue-type">タイプ: ${issue.structure_type}</div>` : ''}
      </div>
    `;
  }

  /**
   * Attach event listeners.
   */
  function attachEventListeners() {
    // Validation type checkboxes
    container.querySelectorAll('input[name="validationType"]').forEach(checkbox => {
      checkbox.addEventListener('change', () => {
        updateValidationTypes();
      });
    });

    // Run validation button
    const runBtn = container.querySelector('#runValidation');
    if (runBtn) {
      runBtn.addEventListener('click', handleRunValidation);
    }

    // Severity section toggles
    container.querySelectorAll('.severity-header').forEach(header => {
      header.addEventListener('click', () => {
        const severity = header.dataset.severity;
        toggleSeveritySection(severity);
      });
    });
  }

  /**
   * Update validation types from checkboxes.
   */
  function updateValidationTypes() {
    const checkboxes = container.querySelectorAll('input[name="validationType"]:checked');
    formValues.validationTypes = Array.from(checkboxes).map(cb => cb.value);
  }

  /**
   * Toggle severity section expanded state.
   */
  function toggleSeveritySection(severity) {
    if (expandedCategories.has(severity)) {
      expandedCategories.delete(severity);
    } else {
      expandedCategories.add(severity);
    }
    render();
  }

  /**
   * Handle run validation.
   */
  async function handleRunValidation() {
    // Save form values before render
    updateValidationTypes();

    if (formValues.validationTypes.length === 0) {
      alert('少なくとも1つの検証タイプを選択してください');
      return;
    }

    try {
      isLoading = true;
      render();

      validationResult = await verificationService.validateConfig(
        snapshotName,
        networkName,
        formValues.validationTypes
      );
      validationResult.query_type = 'config-validation';

    } catch (error) {
      console.error('Failed to validate config:', error);
      alert(`検証に失敗しました: ${error.message}`);
    } finally {
      isLoading = false;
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
    destroy
  };
}
