# Research: Advanced Network Verification

**Date**: 2025-01-22
**Feature**: 004-advanced-verification

## Research Areas

### 1. Protocol-Specific Reachability (HeaderConstraints)

**Decision**: `HeaderConstraints`の`ipProtocols`パラメータを使用してプロトコル指定

**Rationale**: pybatfishの`HeaderConstraints`クラスは`ipProtocols`パラメータをサポートしており、ICMP(1)、TCP(6)、UDP(17)等のプロトコル番号またはプロトコル名を指定可能。

**Implementation**:
```python
from pybatfish.datamodel import HeaderConstraints

# ICMP reachability
headers = HeaderConstraints(
    srcIps=src_ip,
    dstIps=dst_ip,
    ipProtocols=["ICMP"]
)

# TCP with port
headers = HeaderConstraints(
    srcIps=src_ip,
    dstIps=dst_ip,
    ipProtocols=["TCP"],
    dstPorts="80"
)
```

**Alternatives considered**:
- カスタムフィルタリング（rejected: Batfish-First原則違反）

---

### 2. Bulk Reachability Testing (Parallel Execution)

**Decision**: `asyncio.gather`と`concurrent.futures.ThreadPoolExecutor`を使用した並列実行

**Rationale**: pybatfishは同期クライアントだが、複数のreachabilityクエリを並列実行することで50ノード30秒以内の目標を達成可能。ThreadPoolExecutorを使用してBatfishセッションをスレッドプールで実行。

**Implementation**:
```python
from concurrent.futures import ThreadPoolExecutor, as_completed

def verify_bulk_reachability(nodes, dst_ip, max_workers=10):
    results = {}
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(verify_single_node, node, dst_ip): node
            for node in nodes
        }
        for future in as_completed(futures):
            node = futures[future]
            try:
                results[node] = future.result()
            except Exception as e:
                results[node] = {"status": "ERROR", "error": str(e)}
    return results
```

**Alternatives considered**:
- 順次実行（rejected: 50ノード×5秒=250秒、目標未達）
- asyncio native（rejected: pybatfishが同期クライアント）

---

### 3. ACL Unreachable Rule Detection

**Decision**: Batfishの`filterLineReachability()`クエリを使用

**Rationale**: `filterLineReachability()`はACLの各行が到達可能かどうかを分析し、シャドウされたルールを検出する。Batfish標準機能であり、Constitution準拠。

**Implementation**:
```python
# Get unreachable ACL lines
answer = bf.q.filterLineReachability(
    filters="/.*/"  # All filters
).answer()
df = answer.frame()

# Filter for unreachable lines
unreachable = df[df['Unreachable_Line'] == True]
```

**Output columns**:
- `Filter_Name`: ACL名
- `Line_Index`: ルール行番号
- `Line_Content`: ルール内容
- `Unreachable_Line`: 到達不能フラグ
- `Blocking_Line_Index`: シャドウしている行番号
- `Blocking_Line_Content`: シャドウしているルール内容

**Alternatives considered**:
- カスタムACL分析ロジック（rejected: Batfish-First原則違反）

---

### 4. Node Failure Simulation

**Decision**: `PathConstraints`の`forbiddenLocations`パラメータを使用

**Rationale**: Batfishの`reachability()`クエリは`PathConstraints`を受け付け、`forbiddenLocations`で特定のノードやインターフェースを経路から除外できる。これにより障害シミュレーションが可能。

**Implementation**:
```python
from pybatfish.datamodel.flow import PathConstraints

# Simulate node failure
path_constraints = PathConstraints(
    forbiddenLocations=["router1"]  # Node to exclude
)

answer = bf.q.reachability(
    pathConstraints=path_constraints,
    headers=headers
).answer()
```

**Multiple failures**:
```python
# Simulate multiple node failures
path_constraints = PathConstraints(
    forbiddenLocations=["router1", "router2", "switch1[Ethernet1/1]"]
)
```

**Alternatives considered**:
- スナップショット編集（rejected: 複雑、非効率）
- カスタム経路計算（rejected: Batfish-First原則違反）

---

### 5. ACL Change Diff Verification

**Decision**: 2つのスナップショットに対して同一トラフィックの`searchFilters()`結果を比較

**Rationale**: Batfishの`compareSameness()`は構造比較であり、動作比較には適さない。代わりに、代表的なトラフィックパターンに対して両スナップショットで`searchFilters()`を実行し、結果を比較する。

**Implementation**:
```python
def compare_acl_behavior(snapshot1, snapshot2, traffic_patterns):
    diffs = []
    for pattern in traffic_patterns:
        result1 = bf.q.searchFilters(
            snapshot=snapshot1,
            headers=pattern
        ).answer().frame()

        result2 = bf.q.searchFilters(
            snapshot=snapshot2,
            headers=pattern
        ).answer().frame()

        if not result1.equals(result2):
            diffs.append({
                "pattern": pattern,
                "before": result1.to_dict(),
                "after": result2.to_dict()
            })
    return diffs
```

**Traffic patterns generation**:
- 代表的なsrc/dst IPペア
- 主要プロトコル（TCP/UDP/ICMP）
- 主要ポート（80, 443, 22, 53等）

**Alternatives considered**:
- `compareSameness()`のみ（rejected: 構造比較であり動作変化を検出できない）
- テキスト差分（rejected: 意味論的変化を検出できない）

---

### 6. Pre-Deployment Configuration Validation

**Decision**: `initIssues()`と`parseWarning()`クエリを使用

**Rationale**: Batfishはスナップショット初期化時に設定ファイルをパースし、エラーや警告を記録する。これらのクエリで検出可能。

**Implementation**:
```python
# Get parse warnings (syntax issues)
parse_warnings = bf.q.parseWarning().answer().frame()

# Get initialization issues (logical issues)
init_issues = bf.q.initIssues().answer().frame()

# Get undefined references
undefined_refs = bf.q.undefinedReferences().answer().frame()

# Get unused structures
unused = bf.q.unusedStructures().answer().frame()
```

**Validation categories**:
1. **Parse Warnings**: 構文エラー、未認識キーワード
2. **Init Issues**: 初期化エラー
3. **Undefined References**: 参照されているが定義されていない構造
4. **Unused Structures**: 定義されているが使用されていない構造

**Alternatives considered**:
- カスタムパーサー（rejected: Batfish-First原則違反）
- 外部リンター（rejected: Batfishと重複、一貫性なし）

---

### 7. Export Functionality (CSV/JSON)

**Decision**: pandas DataFrame操作とFastAPIのStreamingResponseを使用

**Rationale**: Batfishクエリ結果はpandas DataFrameとして返される。DataFrameの`to_csv()`/`to_json()`メソッドを使用して直接エクスポート可能。

**Implementation**:
```python
from fastapi.responses import StreamingResponse
import io

@router.get("/export/csv")
async def export_csv(result_id: str):
    df = get_cached_result(result_id)
    stream = io.StringIO()
    df.to_csv(stream, index=False)
    response = StreamingResponse(
        iter([stream.getvalue()]),
        media_type="text/csv"
    )
    response.headers["Content-Disposition"] = f"attachment; filename=result_{result_id}.csv"
    return response
```

**Alternatives considered**:
- ファイルシステムへの一時保存（rejected: 複雑、クリーンアップ必要）

---

## Dependencies

| Dependency | Version | Purpose |
|------------|---------|---------|
| pybatfish | 2025.07.07 | Batfish Python client |
| pandas | >=1.5.0 | DataFrame operations |
| concurrent.futures | stdlib | Parallel execution |
| FastAPI | >=0.100.0 | API endpoints |

## Risk Assessment

| Risk | Mitigation |
|------|------------|
| Batfish クエリタイムアウト | 個別クエリにタイムアウト設定、部分失敗時は継続 |
| 大規模ネットワークでの並列実行 | max_workers制限（デフォルト10）、設定可能 |
| メモリ使用量（大量結果） | ストリーミングエクスポート、ページネーション |
