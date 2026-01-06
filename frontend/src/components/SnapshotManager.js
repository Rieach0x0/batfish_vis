/**
 * SnapshotManager component.
 *
 * UI component for listing, selecting, and deleting Batfish snapshots.
 */

import snapshotService from '../services/snapshotService.js';

/**
 * Create and render SnapshotManager component.
 *
 * @param {HTMLElement} container - Container element to render into
 * @param {Function} onSnapshotSelected - Callback when snapshot is selected
 * @returns {Object} Component instance with refresh() and destroy() methods
 */
export function createSnapshotManager(container, onSnapshotSelected = null) {
  let snapshots = [];
  let activeSnapshot = null;
  let isLoading = false;

  // Render component HTML
  function render() {
    container.innerHTML = `
      <div class="snapshot-manager">
        <div class="manager-header">
          <h2>スナップショット</h2>
          <button id="refresh-btn" class="btn btn-sm btn-secondary">
            再読み込み
          </button>
        </div>

        <div id="loading-indicator" class="loading" style="display: none;">
          スナップショットを読み込み中...
        </div>

        <div id="error-message" class="error-message" style="display: none;"></div>

        <div id="snapshot-list" class="snapshot-list">
          <!-- Snapshot items will be rendered here -->
        </div>

        <div id="empty-state" class="empty-state" style="display: none;">
          <p>スナップショットがありません</p>
          <small>開始するにはスナップショットを作成してください</small>
        </div>
      </div>
    `;

    attachEventListeners();
    loadSnapshots();
  }

  // Attach event listeners
  function attachEventListeners() {
    const refreshBtn = container.querySelector('#refresh-btn');
    refreshBtn.addEventListener('click', () => loadSnapshots());
  }

  // Load snapshots from API
  async function loadSnapshots() {
    if (isLoading) return;

    isLoading = true;
    showLoading(true);
    hideError();

    try {
      snapshots = await snapshotService.listSnapshots();

      renderSnapshotList();
      showLoading(false);

      if (snapshots.length === 0) {
        showEmptyState(true);
      } else {
        showEmptyState(false);
      }

    } catch (error) {
      console.error('Failed to load snapshots', error);
      showLoading(false);
      showError('スナップショットの読み込みに失敗しました。Batfish接続を確認してください。');

    } finally {
      isLoading = false;
    }
  }

  // Render snapshot list
  function renderSnapshotList() {
    const listContainer = container.querySelector('#snapshot-list');
    listContainer.innerHTML = '';

    snapshots.forEach(snapshot => {
      const item = createSnapshotItem(snapshot);
      listContainer.appendChild(item);
    });
  }

  // Create snapshot list item element
  function createSnapshotItem(snapshot) {
    const item = document.createElement('div');
    item.className = 'snapshot-item';
    if (activeSnapshot && activeSnapshot.name === snapshot.name) {
      item.classList.add('active');
    }

    // Format date
    const createdDate = new Date(snapshot.created_at).toLocaleString('ja-JP');

    // Status badge
    const statusClass = snapshot.status === 'COMPLETE' ? 'status-success' : 'status-warning';

    item.innerHTML = `
      <div class="snapshot-info">
        <div class="snapshot-name">${snapshot.name}</div>
        <div class="snapshot-meta">
          <span class="badge ${statusClass}">${snapshot.status}</span>
          <span class="meta-item">📊 ${snapshot.device_count}台</span>
          <span class="meta-item">📁 ${snapshot.config_file_count}ファイル</span>
          <span class="meta-item">🕒 ${createdDate}</span>
        </div>
        ${snapshot.parse_errors && snapshot.parse_errors.length > 0 ? `
          <div class="parse-error-badge">
            ⚠️ ${snapshot.parse_errors.length}件のパースエラー
          </div>
        ` : ''}
      </div>
      <div class="snapshot-actions">
        <button class="btn btn-sm btn-primary select-btn" data-snapshot="${snapshot.name}" data-network="${snapshot.network}">
          選択
        </button>
        <button class="btn btn-sm btn-danger delete-btn" data-snapshot="${snapshot.name}" data-network="${snapshot.network}">
          削除
        </button>
      </div>
    `;

    // Attach item event listeners
    const selectBtn = item.querySelector('.select-btn');
    const deleteBtn = item.querySelector('.delete-btn');

    selectBtn.addEventListener('click', () => handleSnapshotSelect(snapshot));
    deleteBtn.addEventListener('click', () => handleSnapshotDelete(snapshot));

    return item;
  }

  // Handle snapshot selection
  function handleSnapshotSelect(snapshot) {
    activeSnapshot = snapshot;
    renderSnapshotList();

    if (onSnapshotSelected) {
      onSnapshotSelected(snapshot);
    }

    showSuccess(`スナップショット「${snapshot.name}」を選択しました`);
  }

  // Handle snapshot deletion
  async function handleSnapshotDelete(snapshot) {
    const confirmed = confirm(
      `スナップショット「${snapshot.name}」を削除してもよろしいですか？\n\n` +
      `この操作は元に戻せません。`
    );

    if (!confirmed) return;

    try {
      await snapshotService.deleteSnapshot(snapshot.name, snapshot.network);

      showSuccess(`スナップショット「${snapshot.name}」を削除しました`);

      // Clear active if deleted
      if (activeSnapshot && activeSnapshot.name === snapshot.name) {
        activeSnapshot = null;
        if (onSnapshotSelected) {
          onSnapshotSelected(null);
        }
      }

      // Reload list
      await loadSnapshots();

    } catch (error) {
      console.error('Failed to delete snapshot', error);

      let errorMessage = 'スナップショットの削除に失敗しました';
      if (error.status === 404) {
        errorMessage = 'スナップショットが見つかりません';
      }

      showError(errorMessage);
    }
  }

  // Show/hide loading indicator
  function showLoading(show) {
    const loadingIndicator = container.querySelector('#loading-indicator');
    loadingIndicator.style.display = show ? 'block' : 'none';
  }

  // Show/hide empty state
  function showEmptyState(show) {
    const emptyState = container.querySelector('#empty-state');
    const snapshotList = container.querySelector('#snapshot-list');

    emptyState.style.display = show ? 'block' : 'none';
    snapshotList.style.display = show ? 'none' : 'block';
  }

  // Show error message
  function showError(message) {
    const errorMessage = container.querySelector('#error-message');
    errorMessage.textContent = message;
    errorMessage.style.display = 'block';

    setTimeout(() => {
      errorMessage.style.display = 'none';
    }, 5000);
  }

  // Hide error message
  function hideError() {
    const errorMessage = container.querySelector('#error-message');
    errorMessage.style.display = 'none';
  }

  // Show success message
  function showSuccess(message) {
    // Reuse error message element for success
    const errorMessage = container.querySelector('#error-message');
    errorMessage.textContent = message;
    errorMessage.className = 'success-message';
    errorMessage.style.display = 'block';

    setTimeout(() => {
      errorMessage.style.display = 'none';
      errorMessage.className = 'error-message';
    }, 3000);
  }

  // Initial render
  render();

  // Return component instance
  return {
    refresh() {
      return loadSnapshots();
    },

    getActiveSnapshot() {
      return activeSnapshot;
    },

    destroy() {
      container.innerHTML = '';
    }
  };
}

export default createSnapshotManager;
