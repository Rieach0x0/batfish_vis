# Quickstart: Advanced Network Verification

このガイドでは、高度なネットワーク検証機能の使用方法を説明します。

## 前提条件

- Batfishコンテナが起動していること
- バックエンドサーバーが起動していること（http://localhost:8000）
- フロントエンドが起動していること（http://localhost:5173）
- 有効なスナップショットが作成済みであること

## 1. プロトコル指定付き到達性検証

### UIからの操作

1. 検証パネルで「到達性分析」タブを選択
2. 送信元ノードを選択
3. 宛先IPを入力
4. **プロトコル**ドロップダウンから選択：
   - ICMP（ping検証）
   - TCP（ポート番号を入力）
   - UDP（ポート番号を入力）
5. 「クエリ実行」をクリック

### APIからの操作

```bash
curl -X POST http://localhost:8000/api/verification/reachability/protocol \
  -H "Content-Type: application/json" \
  -d '{
    "snapshot": "my-snapshot",
    "src_node": "router1",
    "dst_ip": "10.0.0.1",
    "protocol": "ICMP"
  }'
```

TCP/UDPの場合：

```bash
curl -X POST http://localhost:8000/api/verification/reachability/protocol \
  -H "Content-Type: application/json" \
  -d '{
    "snapshot": "my-snapshot",
    "src_node": "router1",
    "dst_ip": "10.0.0.1",
    "protocol": "TCP",
    "dst_port": 80
  }'
```

---

## 2. 一括到達性テスト

### UIからの操作

1. 検証パネルで「一括到達性」タブを選択
2. 宛先IP（例：DNSサーバー 8.8.8.8）を入力
3. オプション：プロトコルとポートを指定
4. 「全ノードからテスト」をクリック
5. 結果一覧で到達可能/不可能を確認
6. 到達不可ノードをクリックして詳細トレースを表示

### APIからの操作

```bash
curl -X POST http://localhost:8000/api/verification/bulk-reachability \
  -H "Content-Type: application/json" \
  -d '{
    "snapshot": "my-snapshot",
    "dst_ip": "8.8.8.8",
    "protocol": "ICMP",
    "max_parallel": 10
  }'
```

**レスポンス例：**

```json
{
  "query_id": "q_123456789",
  "total_nodes": 10,
  "reachable_count": 8,
  "unreachable_count": 1,
  "error_count": 1,
  "results": [
    {"node": "router1", "status": "REACHABLE"},
    {"node": "router2", "status": "UNREACHABLE", "failure_reason": "ACL_DENIED"},
    {"node": "switch1", "status": "ERROR", "failure_reason": "Query timeout"}
  ]
}
```

---

## 3. ACL到達不能ルール検出

### UIからの操作

1. 検証パネルで「ACL分析」タブを選択
2. 「到達不能ルール検出」をクリック
3. シャドウされたルールの一覧を確認
4. ルールをクリックして、シャドウしている上位ルールを確認

### APIからの操作

```bash
curl -X POST http://localhost:8000/api/verification/acl-unreachable \
  -H "Content-Type: application/json" \
  -d '{
    "snapshot": "my-snapshot",
    "filter_pattern": "/.*/"
  }'
```

**レスポンス例：**

```json
{
  "query_id": "q_123456789",
  "unreachable_count": 2,
  "shadowed_rules": [
    {
      "node": "firewall1",
      "filter_name": "OUTSIDE_IN",
      "line_index": 15,
      "line_content": "permit tcp any host 10.0.0.5 eq 80",
      "blocking_line_index": 10,
      "blocking_line_content": "deny ip any 10.0.0.0/24"
    }
  ]
}
```

---

## 4. 障害シミュレーション

### UIからの操作（トポロジー図から）

1. トポロジー図で障害をシミュレーションしたいノードを**右クリック**
2. コンテキストメニューから「障害シミュレーション」を選択
3. シミュレーション設定ダイアログで：
   - 送信元ノードを選択
   - 宛先IPを入力
4. 「シミュレーション実行」をクリック
5. 結果を確認：
   - 迂回経路の有無
   - SPOF（単一障害点）警告

### UIからの操作（検証パネルから）

1. 検証パネルで「障害シミュレーション」タブを選択
2. 無効化するノード/インターフェースをリストから選択
3. 送信元と宛先を設定
4. 「シミュレーション実行」をクリック

### APIからの操作

```bash
curl -X POST http://localhost:8000/api/verification/failure-simulation \
  -H "Content-Type: application/json" \
  -d '{
    "snapshot": "my-snapshot",
    "failed_nodes": ["router2"],
    "src_node": "router1",
    "dst_ip": "10.0.0.100"
  }'
```

**複数障害シミュレーション：**

```bash
curl -X POST http://localhost:8000/api/verification/failure-simulation \
  -H "Content-Type: application/json" \
  -d '{
    "snapshot": "my-snapshot",
    "failed_nodes": ["router2"],
    "failed_interfaces": ["router1:GigabitEthernet0/1"],
    "src_node": "router1",
    "dst_ip": "10.0.0.100"
  }'
```

---

## 5. ACL差分比較

### UIからの操作

1. 検証パネルで「ACL差分」タブを選択
2. 「変更前スナップショット」を選択
3. 「変更後スナップショット」を選択
4. 「差分分析」をクリック
5. 許可→拒否、拒否→許可の変更を確認

### APIからの操作

```bash
curl -X POST http://localhost:8000/api/verification/acl-diff \
  -H "Content-Type: application/json" \
  -d '{
    "snapshot_before": "snapshot-v1",
    "snapshot_after": "snapshot-v2"
  }'
```

---

## 6. 設定事前検証

### UIからの操作

1. 検証パネルで「設定検証」タブを選択
2. スナップショットを選択（または新しい設定ファイルをアップロード）
3. 検証タイプを選択：
   - 構文エラー
   - 未定義参照
   - 未使用構造
   - 論理問題
4. 「検証実行」をクリック
5. 問題一覧を確認（エラー/警告/情報）

### APIからの操作

```bash
curl -X POST http://localhost:8000/api/verification/config-validation \
  -H "Content-Type: application/json" \
  -d '{
    "snapshot": "my-snapshot",
    "validation_types": ["PARSE", "UNDEFINED_REF", "UNUSED"]
  }'
```

---

## 7. 結果のエクスポート

### UIからの操作

1. 検証結果が表示されている状態で
2. 「エクスポート」ボタンをクリック
3. フォーマット（CSV/JSON）を選択
4. ファイルがダウンロードされる

### APIからの操作

**CSV形式：**

```bash
curl "http://localhost:8000/api/verification/export?result_id=q_123456789&format=csv" \
  -o result.csv
```

**JSON形式：**

```bash
curl "http://localhost:8000/api/verification/export?result_id=q_123456789&format=json" \
  -o result.json
```

---

## トラブルシューティング

### 一括テストがタイムアウトする

- `max_parallel`を減らす（デフォルト10 → 5）
- 大規模ネットワークでは段階的にテスト

### ACL分析で「フィルタが見つからない」

- `filter_pattern`が正しいか確認
- スナップショットにACL設定が含まれているか確認

### 障害シミュレーションで迂回経路が見つからない

- これはSPOF（単一障害点）を意味する
- ネットワーク設計の冗長性を見直す

---

## 設定オプション

環境変数で各種設定が可能：

```bash
# .env
BULK_REACHABILITY_MAX_PARALLEL=10   # 一括テストの並列実行数
BATFISH_QUERY_TIMEOUT=300           # クエリタイムアウト（秒）
BATFISH_DEBUG=true                  # デバッグモード（生のBatfish結果を保持）
```

### デバッグモード

`BATFISH_DEBUG=true`を設定すると、最後のクエリの生のBatfish結果を保持し、
問題調査に活用できます。
