# batfish_vis Development Guidelines

Auto-generated from all feature plans. Last updated: 2025-11-21

## Active Technologies
- Batfish内蔵ストレージ (スナップショットデータ), ファイルシステム (設定ファイル一時保存) (001-batfish-snapshot-topology)
- Python 3.11 (backend), JavaScript ES2022 (frontend) (003-node-detail-panel)
- Batfish internal storage (snapshot data), filesystem (temporary config files) (003-node-detail-panel)
- Python 3.11 (backend), JavaScript ES2022 (frontend) + FastAPI, pybatfish v2025.07.07, D3.js v7, Pydantic V2 (004-advanced-verification)
- Batfish internal storage (snapshots), filesystem (temporary config files) (004-advanced-verification)

- Python 3.11 (バックエンド), JavaScript ES2022 (フロントエンド) (002-topology-hover-info)

## Project Structure

```text
backend/
frontend/
tests/
```

## Commands

cd src; pytest; ruff check .

## Code Style

Python 3.11 (バックエンド), JavaScript ES2022 (フロントエンド): Follow standard conventions

## Recent Changes
- 004-advanced-verification: Added Python 3.11 (backend), JavaScript ES2022 (frontend) + FastAPI, pybatfish v2025.07.07, D3.js v7, Pydantic V2
- 003-node-detail-panel: Added Python 3.11 (backend), JavaScript ES2022 (frontend)
- 001-batfish-snapshot-topology: Added Python 3.11 (バックエンド), JavaScript ES2022 (フロントエンド)


<!-- MANUAL ADDITIONS START -->
<!-- MANUAL ADDITIONS END -->
