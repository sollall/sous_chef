# sous_chef

中間管理層代替システム（情報集約・要約・一次スクリーニングをLLMに代替するシステム）のMVP実装。

仕様の全体像は [`docs/middle_management_llm_spec.md`](docs/middle_management_llm_spec.md) を参照。
このMVPは仕様書 7章の段階1（対象ツール1種＝GitHub、軽量DB、QA層はClaude API、IFはSlackボット1本）に対応する。

## 構成

```
GitHub（PR / Issue / commit）
    ↓
collectors/github_collector.py   … 収集層（control_table によるカーソル管理で冪等）
    ↓
db/models.py (SQLite/Postgres)   … データ基盤（activity_log: who/what/when/source/raw_text/link + status系）
    ↓
qa/rag.py + qa/llm.py            … 検索・要約層（キーワード検索 + Claude API、事実ベース・ソース明示・⚠️未検証フラグ）
    ↓
interface/slack_bot.py, cli.py   … 部長向けIF（Slack Bolt / CLI）
           └─→ audit/logger.py   … 監査ログ（質問履歴。本人にも `/mylog` で公開）
```

## セットアップ

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env  # 各種トークンを設定
```

`.env` に設定するもの:

| 変数 | 用途 |
|---|---|
| `GITHUB_TOKEN` | 収集対象リポジトリを読めるPersonal Access Token（`repo` read権限） |
| `GITHUB_REPOS` | 収集対象。`owner/repo` をカンマ区切りで複数指定可 |
| `ANTHROPIC_API_KEY` | 要約層（Claude API） |
| `CLAUDE_MODEL` | 既定 `claude-sonnet-5` |
| `SLACK_BOT_TOKEN` / `SLACK_APP_TOKEN` | Slackボット（Socket Mode）。`app_mentions:read`, `chat:write`, `commands` スコープと `/mylog` スラッシュコマンドの登録が必要 |
| `DATABASE_URL` | 既定 `sqlite:///./sous_chef.db`。Postgresへ切り替える場合はそのままDSNを指定 |

## 使い方

### 1. 業務ログ収集（GitHub）

```bash
python scripts/run_collector.py
```

定期実行する場合は cron や既存のAzure Functions（Flex Consumption）等から上記スクリプト、
または `POST /collect`（`uvicorn sous_chef.app:app` で起動）を呼び出す。

### 2. 部長への状況照会

Slack無しでの動作確認用CLI:

```bash
python -m sous_chef.interface.cli ask "先週のPRの状況は？" --as manager1
```

Slackボット（Socket Mode）:

```bash
python -m sous_chef.interface.slack_bot
```

起動後、Slack上で `@sous_chef <質問>` にメンションすると回答する。

### 3. 監査ログの本人公開

```bash
python -m sous_chef.interface.cli mylog <GitHubユーザー名>
```

Slack上では `/mylog <GitHubユーザー名>` で自分についての質問履歴を確認できる。

## テスト

```bash
pytest
```

## MVPでの既知の制約（仕様書との差分）

- 対象ツールはGitHubのみ（Slack/Jira/カレンダーは未実装、仕様書7章の検証フェーズで拡張）
- データ基盤はSnowflake/dbtではなくSQLite/Postgresの正規化テーブル。将来Snowflakeへ移行しやすいスキーマにしている
- 検索層はベクトルDBを使わないキーワードマッチ実装（データ量が増えたら埋め込み検索に置き換える）
- 検証ゲート（4.6）・タスクオーケストレーション層（4.7）は未実装。実務担当者がLLMエージェントになる段階（仕様書7章フェーズ3）で追加する
- PIIマスキング・除外設定UI（5章非機能要件）は未実装
