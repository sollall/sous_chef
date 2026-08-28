# sous_chef

中間管理層代替システム（情報集約・要約・一次スクリーニングをLLMに代替するシステム）のMVP実装。

仕様の全体像は [`docs/middle_management_llm_spec.md`](docs/middle_management_llm_spec.md) を参照。
このMVPは仕様書 7章の段階1（対象ツール1種＝GitHub、QA層はClaude API、IFはSlackボット1本）に対応する。

## 構成

活動ログはDBに蓄積せず、質問のたびにGitHubから都度ライブ取得する（`ACTIVITY_SOURCE=live`、既定）。
一方で監査ログ（誰が何を聞いたか、仕様書4.8）は透明性確保のため常にDBへ保存する。

```
                          GitHub（PR / Issue / commit）
                                  ↓ 質問のたびにAPI呼び出し
        collectors/github_live_source.py（既定） … ActivitySource実装（ライブ取得、DB不要）
                                  ↓ ActivityEntry
                    qa/llm.py（Claude API）        … 要約層（事実ベース・ソース明示・⚠️未検証フラグ）
                                  ↓
        interface/slack_bot.py, cli.py            … 部長向けIF（Slack Bolt / CLI）
                                  └─→ db/models.py (audit_log) … 監査ログ（本人にも `/mylog` で公開）
```

`qa/llm.py` は `qa/activity_source.py` の `ActivityEntry` / `ActivitySource` にのみ依存しており、
取得元をDBに差し替えたくなった場合は `ACTIVITY_SOURCE=db` にするだけでよい
（`qa/db_source.py` が `db/models.py` の `activity_log` テーブルを検索する。
事前に `collectors/github_collector.py` ＋ `scripts/run_collector.py` でデータを収集しておく必要がある。
このバッチ収集層は control_table によるカーソル管理で冪等）。他の層のコードは変更不要。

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
| `ACTIVITY_SOURCE` | `live`（既定、DB不要でGitHubから都度取得）または `db`（事前収集したactivity_logを検索） |
| `GITHUB_LOOKBACK_DAYS` | `live`時に遡って取得する日数（既定30日） |
| `ANTHROPIC_API_KEY` | 要約層（Claude API） |
| `CLAUDE_MODEL` | 既定 `claude-sonnet-5` |
| `SLACK_BOT_TOKEN` / `SLACK_APP_TOKEN` | Slackボット（Socket Mode）。`app_mentions:read`, `chat:write`, `commands` スコープと `/mylog` スラッシュコマンドの登録が必要 |
| `DATABASE_URL` | 既定 `sqlite:///./sous_chef.db`。Postgresへ切り替える場合はそのままDSNを指定 |

## 使い方

既定（`ACTIVITY_SOURCE=live`）では収集バッチは不要。`GITHUB_TOKEN` / `GITHUB_REPOS` /
`ANTHROPIC_API_KEY` を設定すればすぐに質問できる。

### （任意）DBに切り替える場合の事前収集

`ACTIVITY_SOURCE=db` を使う場合のみ、事前にGitHubの活動ログをDBへ収集しておく。

```bash
python scripts/run_collector.py
```

定期実行する場合は cron や既存のAzure Functions（Flex Consumption）等から上記スクリプト、
または `POST /collect`（`uvicorn sous_chef.app:app` で起動）を呼び出す。

### 1. 部長への状況照会

Slack無しでの動作確認用CLI:

```bash
python -m sous_chef.interface.cli ask "先週のPRの状況は？" --as manager1
```

Slackボット（Socket Mode）:

```bash
python -m sous_chef.interface.slack_bot
```

起動後、Slack上で `@sous_chef <質問>` にメンションすると回答する。

### 2. 監査ログの本人公開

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
- 活動ログはDBに蓄積せず、質問のたびにGitHubからライブ取得する（既定）。データ基盤（4.3）としての
  正規化テーブル・Snowflake/dbtは、`ACTIVITY_SOURCE=db` に切り替えたときに使う経路として用意してある
- 検索層はベクトルDBを使わないキーワードマッチ実装（データ量が増えたら埋め込み検索に置き換える）
- 検証ゲート（4.6）・タスクオーケストレーション層（4.7）は未実装。実務担当者がLLMエージェントになる段階（仕様書7章フェーズ3）で追加する。
  ステータスの時系列比較が必要になるため、その段階では `ACTIVITY_SOURCE=db` への切り替えが前提になる
- PIIマスキング・除外設定UI（5章非機能要件）は未実装
