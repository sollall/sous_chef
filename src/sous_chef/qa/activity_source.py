"""検索層が要約層に渡す「活動ログ」の共通インターフェース。

今回はDBを挟まずGitHubから都度ライブ取得する構成にするが、要約層（qa/llm.py）は
この `ActivityEntry` / `ActivitySource` だけに依存させておくことで、
将来「取得元をDB（activity_logテーブル）に差し替える」変更を他の層に影響させずに行える。
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Protocol


@dataclass
class ActivityEntry:
    source: str
    who: str
    what: str
    when: dt.datetime
    raw_text: str
    link: str
    self_reported_status: str | None = None
    verified_status: str | None = None
    """検証ゲート通過後の実態ステータス（仕様書 4.3, 4.6）。検証ゲート未実装のため常にNone。"""


class ActivitySource(Protocol):
    """質問文から関連する活動ログを取得するインターフェース。"""

    def search(self, question: str, limit: int = 20) -> list[ActivityEntry]: ...


def get_activity_source() -> ActivitySource:
    """設定（`ACTIVITY_SOURCE`）に応じた取得元を返す。

    - "live"（既定）: GitHub APIから都度ライブ取得する。DB不要でMVPとして最も単純。
    - "db": 事前に `scripts/run_collector.py` 等で `activity_log` テーブルへ収集したデータを検索する。
      収集ログの蓄積・履歴比較・検証ゲート（4.6）等、時系列の保存が必要になった段階で切り替える。
    """
    from sous_chef.config import settings

    if settings.activity_source == "db":
        from sous_chef.qa.db_source import DbActivitySource

        return DbActivitySource()

    from sous_chef.collectors.github_live_source import GithubLiveSource

    return GithubLiveSource()
