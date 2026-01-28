# Implementation Plan: Advanced Network Verification

**Branch**: `004-advanced-verification` | **Date**: 2025-01-22 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/004-advanced-verification/spec.md`

## Summary

高度なネットワーク検証機能を実装する。既存のVerificationServiceを拡張し、プロトコル指定付き到達性検証、一括到達性テスト、ACL到達不能ルール検出、障害シミュレーション、ACL差分比較、設定事前検証の6つの機能を追加する。すべての検証はBatfishクエリを使用し、結果はCSV/JSON形式でエクスポート可能とする。

## Technical Context

**Language/Version**: Python 3.11 (backend), JavaScript ES2022 (frontend)
**Primary Dependencies**: FastAPI, pybatfish v2025.07.07, D3.js v7, Pydantic V2
**Storage**: Batfish internal storage (snapshots), filesystem (temporary config files)
**Testing**: pytest (backend), Jest (frontend)
**Target Platform**: Windows + WSL2 Ubuntu 22.04, Docker Desktop (Batfish container)
**Project Type**: Web application (backend + frontend)
**Performance Goals**:
- プロトコル指定到達性: 5秒以内
- 一括到達性テスト(50ノード): 30秒以内
- ACL到達不能ルール検出(100ルール): 10秒以内
**Constraints**:
- 並列実行: デフォルト10、設定可能
- 部分失敗時は継続実行
**Scale/Scope**: 100ノード以上のネットワーク対応

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Batfish-First Integration | ✅ PASS | すべての検証はpybatfish経由でBatfishクエリを使用 |
| II. Topology Visualization as Contract | ✅ PASS | 障害シミュレーションの視覚化はBatfishトポロジーデータに基づく |
| III. Configuration Validation is Non-Negotiable | ✅ PASS | reachability, searchFilters, filterLineReachability等のBatfish questionsを使用 |
| IV. Test-First Verification Workflow | ⚠️ REQUIRES | pytest/Jestでのテスト実装が必須。テストフィクスチャ（multi-vendor configs）を準備 |
| V. Observability & Debuggability | ⚠️ REQUIRES | Batfish操作のログ記録、デバッグモード（生データ表示）を実装 |

**Gate Result**: PASS with conditions (Test-First and Observability requirements noted)

## Project Structure

### Documentation (this feature)

```text
specs/004-advanced-verification/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (OpenAPI schemas)
└── tasks.md             # Phase 2 output (/speckit.tasks command)
```

### Source Code (repository root)

```text
backend/
├── src/
│   ├── models/
│   │   └── verification.py      # 拡張: BulkReachabilityResult, ShadowedRule, FailureScenario等
│   ├── services/
│   │   └── verification_service.py  # 拡張: 6つの新検証メソッド追加
│   └── api/
│       └── verification_api.py  # 拡張: 新エンドポイント追加
└── tests/
    └── unit/
        └── test_verification_service.py  # 新規: ユニットテスト

frontend/
├── src/
│   ├── components/
│   │   ├── VerificationPanel.js     # 拡張: プロトコル選択、一括テストUI
│   │   ├── BulkReachabilityResults.js  # 新規: 一括テスト結果表示
│   │   ├── FailureSimulationPanel.js   # 新規: 障害シミュレーションUI
│   │   └── ACLAnalysisPanel.js         # 新規: ACL分析UI
│   └── services/
│       └── verificationService.js   # 拡張: 新APIクライアント追加
└── tests/
    └── unit/
        └── VerificationPanel.test.js  # 拡張: 新機能テスト
```

**Structure Decision**: 既存のWeb application構造を維持し、backend/frontend両方を拡張する。新規コンポーネントは既存パターンに従って追加。

## Complexity Tracking

> No constitution violations requiring justification.

| Item | Decision | Rationale |
|------|----------|-----------|
| 並列実行 | asyncio.gather使用 | Batfishクエリは同期的だが、複数クエリを並列化することでSC-002達成 |
| 右クリックメニュー | 既存TopologyVisualization拡張 | 新規コンポーネント不要、既存UIパターンに統合 |

## Batfish Questions Mapping

| 機能 | Batfish Question | Parameters |
|------|------------------|------------|
| プロトコル指定到達性 | `reachability()` | HeaderConstraints with ipProtocols |
| 一括到達性テスト | `reachability()` (並列) | 各ノードをstartLocationとして |
| ACL到達不能ルール | `filterLineReachability()` | filters pattern |
| 障害シミュレーション | `reachability()` | PathConstraints with forbiddenLocations |
| ACL差分比較 | `compareSameness()` or custom diff | 2 snapshots comparison |
| 設定検証 | `initIssues()`, `parseWarning()` | snapshot initialization results |
