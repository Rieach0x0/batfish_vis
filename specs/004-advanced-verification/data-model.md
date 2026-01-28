# Data Model: Advanced Network Verification

**Date**: 2025-01-22
**Feature**: 004-advanced-verification

## Entities

### 1. ProtocolReachabilityRequest

到達性検証リクエスト（プロトコル指定付き）

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| snapshot | string | Yes | スナップショット名 |
| network | string | No | ネットワーク名（default: "default"） |
| src_node | string | Yes | 送信元ノード名 |
| dst_ip | string | Yes | 宛先IPアドレス |
| protocol | enum | No | プロトコル（ICMP, TCP, UDP）default: null（全プロトコル） |
| dst_port | integer | No | 宛先ポート（TCP/UDP時のみ、1-65535） |
| src_port | integer | No | 送信元ポート（TCP/UDP時のみ、1-65535） |

**Validation Rules**:
- `dst_ip`: 有効なIPv4アドレス形式
- `dst_port`: protocolがTCPまたはUDPの場合のみ有効
- `src_port`: protocolがTCPまたはUDPの場合のみ有効

---

### 2. BulkReachabilityRequest

一括到達性テストリクエスト

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| snapshot | string | Yes | スナップショット名 |
| network | string | No | ネットワーク名（default: "default"） |
| dst_ip | string | Yes | 宛先IPアドレス |
| protocol | enum | No | プロトコル（ICMP, TCP, UDP） |
| dst_port | integer | No | 宛先ポート |
| max_parallel | integer | No | 最大並列数（default: 10、1-50） |

---

### 3. BulkReachabilityResult

一括到達性テスト結果

| Field | Type | Description |
|-------|------|-------------|
| query_id | string | クエリID |
| executed_at | datetime | 実行時刻 |
| dst_ip | string | 宛先IPアドレス |
| protocol | string | 使用プロトコル |
| total_nodes | integer | テスト対象ノード総数 |
| reachable_count | integer | 到達可能ノード数 |
| unreachable_count | integer | 到達不可ノード数 |
| error_count | integer | エラーノード数 |
| execution_time_ms | integer | 実行時間（ミリ秒） |
| results | array[NodeReachabilityResult] | 各ノードの結果 |

---

### 4. NodeReachabilityResult

個別ノード到達性結果

| Field | Type | Description |
|-------|------|-------------|
| node | string | ノード名 |
| status | enum | ステータス（REACHABLE, UNREACHABLE, ERROR） |
| disposition | string | Batfish disposition（ACCEPTED, DENIED, NO_ROUTE等） |
| failure_reason | string | 失敗理由（UNREACHABLE/ERROR時） |
| blocking_acl | string | ブロックしているACL名（該当時） |
| flow_trace | FlowTrace | フロートレース（詳細） |

---

### 5. ACLUnreachableRuleRequest

ACL到達不能ルール検出リクエスト

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| snapshot | string | Yes | スナップショット名 |
| network | string | No | ネットワーク名 |
| filter_pattern | string | No | フィルタ名パターン（正規表現、default: "/.*/"） |
| nodes | array[string] | No | 対象ノードリスト（指定なしで全ノード） |

---

### 6. ShadowedRule

到達不能（シャドウ）ルール情報

| Field | Type | Description |
|-------|------|-------------|
| node | string | ノード名 |
| filter_name | string | ACL/フィルタ名 |
| line_index | integer | シャドウされたルールの行番号 |
| line_content | string | シャドウされたルールの内容 |
| blocking_line_index | integer | シャドウしている上位ルールの行番号 |
| blocking_line_content | string | シャドウしている上位ルールの内容 |
| different_action | boolean | アクションが異なるか（permit vs deny） |

---

### 7. ACLUnreachableRuleResult

ACL到達不能ルール検出結果

| Field | Type | Description |
|-------|------|-------------|
| query_id | string | クエリID |
| executed_at | datetime | 実行時刻 |
| total_rules_analyzed | integer | 分析したルール総数 |
| unreachable_count | integer | 到達不能ルール数 |
| execution_time_ms | integer | 実行時間 |
| shadowed_rules | array[ShadowedRule] | シャドウルール一覧 |

---

### 8. FailureSimulationRequest

障害シミュレーションリクエスト

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| snapshot | string | Yes | スナップショット名 |
| network | string | No | ネットワーク名 |
| failed_nodes | array[string] | No | 障害ノードリスト |
| failed_interfaces | array[string] | No | 障害インターフェースリスト（format: "node[interface]"） |
| src_node | string | Yes | 送信元ノード |
| dst_ip | string | Yes | 宛先IP |
| protocol | enum | No | プロトコル |

**Validation Rules**:
- `failed_nodes`または`failed_interfaces`の少なくとも一方が必須

---

### 9. FailureSimulationResult

障害シミュレーション結果

| Field | Type | Description |
|-------|------|-------------|
| query_id | string | クエリID |
| executed_at | datetime | 実行時刻 |
| failed_components | array[string] | 無効化したコンポーネント |
| original_path_exists | boolean | 障害前に経路が存在したか |
| alternate_path_exists | boolean | 迂回経路が存在するか |
| is_spof | boolean | 単一障害点（SPOF）か |
| execution_time_ms | integer | 実行時間 |
| original_trace | FlowTrace | 障害前のフロートレース |
| alternate_trace | FlowTrace | 迂回経路のフロートレース（存在時） |

---

### 10. ACLDiffRequest

ACL差分比較リクエスト

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| snapshot_before | string | Yes | 変更前スナップショット名 |
| snapshot_after | string | Yes | 変更後スナップショット名 |
| network | string | No | ネットワーク名 |
| filter_pattern | string | No | フィルタ名パターン |

---

### 11. ACLDiffResult

ACL差分比較結果

| Field | Type | Description |
|-------|------|-------------|
| query_id | string | クエリID |
| executed_at | datetime | 実行時刻 |
| snapshot_before | string | 変更前スナップショット |
| snapshot_after | string | 変更後スナップショット |
| total_changes | integer | 変更総数 |
| permit_to_deny | integer | 許可→拒否の変更数 |
| deny_to_permit | integer | 拒否→許可の変更数 |
| execution_time_ms | integer | 実行時間 |
| changes | array[ACLBehaviorChange] | 変更一覧 |

---

### 12. ACLBehaviorChange

ACL動作変更詳細

| Field | Type | Description |
|-------|------|-------------|
| traffic_pattern | string | トラフィックパターン（src/dst/protocol） |
| action_before | enum | 変更前アクション（PERMIT, DENY） |
| action_after | enum | 変更後アクション |
| filter_name | string | 関連フィルタ名 |
| line_before | string | 変更前のマッチルール |
| line_after | string | 変更後のマッチルール |

---

### 13. ConfigValidationRequest

設定検証リクエスト

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| snapshot | string | Yes | スナップショット名 |
| network | string | No | ネットワーク名 |
| validation_types | array[enum] | No | 検証タイプ（PARSE, LOGIC, UNUSED, UNDEFINED）default: all |

---

### 14. ConfigValidationResult

設定検証結果

| Field | Type | Description |
|-------|------|-------------|
| query_id | string | クエリID |
| executed_at | datetime | 実行時刻 |
| total_issues | integer | 問題総数 |
| error_count | integer | エラー数 |
| warning_count | integer | 警告数 |
| info_count | integer | 情報数 |
| execution_time_ms | integer | 実行時間 |
| issues | array[ConfigIssue] | 問題一覧 |

---

### 15. ConfigIssue

設定問題詳細

| Field | Type | Description |
|-------|------|-------------|
| severity | enum | 重要度（ERROR, WARNING, INFO） |
| category | enum | カテゴリ（PARSE, UNDEFINED_REF, UNUSED, LOGIC） |
| node | string | ノード名 |
| filename | string | 設定ファイル名 |
| line_number | integer | 行番号（該当時） |
| message | string | 問題の説明 |
| suggestion | string | 修正提案（該当時） |

---

### 16. ExportRequest

エクスポートリクエスト

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| result_id | string | Yes | 結果ID（query_id） |
| format | enum | Yes | フォーマット（CSV, JSON） |

---

## Relationships

```
BulkReachabilityResult
    └── 1:N → NodeReachabilityResult
                └── 1:1 → FlowTrace (既存)

ACLUnreachableRuleResult
    └── 1:N → ShadowedRule

FailureSimulationResult
    ├── 1:1 → FlowTrace (original)
    └── 1:1 → FlowTrace (alternate)

ACLDiffResult
    └── 1:N → ACLBehaviorChange

ConfigValidationResult
    └── 1:N → ConfigIssue
```

## Enums

### Protocol
- `ICMP`
- `TCP`
- `UDP`

### ReachabilityStatus
- `REACHABLE`
- `UNREACHABLE`
- `ERROR`

### ACLAction
- `PERMIT`
- `DENY`

### IssueSeverity
- `ERROR`
- `WARNING`
- `INFO`

### IssueCategory
- `PARSE` - 構文エラー
- `UNDEFINED_REF` - 未定義参照
- `UNUSED` - 未使用構造
- `LOGIC` - 論理的問題

### ExportFormat
- `CSV`
- `JSON`
