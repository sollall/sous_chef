"""DB（activity_logテーブル）を検索する ActivitySource 実装。

`ACTIVITY_SOURCE=db` に切り替えたときに使う。事前に `scripts/run_collector.py`
（または `POST /collect`）で `sous_chef.collectors.github_collector` に
データを取り込んでおく必要がある。
"""
from __future__ import annotations

from sous_chef.db.models import ActivityLog
from sous_chef.db.session import get_session
from sous_chef.qa.activity_source import ActivityEntry
from sous_chef.qa.rag import retrieve


def _to_entry(row: ActivityLog) -> ActivityEntry:
    return ActivityEntry(
        source=row.source,
        who=row.who,
        what=row.what,
        when=row.when,
        raw_text=row.raw_text,
        link=row.link,
        self_reported_status=row.self_reported_status,
        verified_status=row.verified_status,
    )


class DbActivitySource:
    def search(self, question: str, limit: int = 20) -> list[ActivityEntry]:
        with get_session() as session:
            rows = retrieve(session, question, limit=limit)
            return [_to_entry(r) for r in rows]
