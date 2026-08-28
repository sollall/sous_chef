from __future__ import annotations

import datetime as dt

from sous_chef.db.models import ActivityLog
from sous_chef.db.session import get_session
from sous_chef.qa.rag import retrieve

_counter = 0


def _seed():
    global _counter
    _counter += 1
    with get_session() as session:
        session.add_all(
            [
                ActivityLog(
                    source="github",
                    external_id=f"repo:pr:1:{_counter}",
                    who="alice",
                    what="PR #1 merged: fix login bug",
                    when=dt.datetime(2026, 8, 1, 10, 0),
                    raw_text="fixed the login bug",
                    link="https://github.com/example/repo/pull/1",
                ),
                ActivityLog(
                    source="github",
                    external_id=f"repo:issue:2:{_counter}",
                    who="bob",
                    what="Issue #2 open: flaky test",
                    when=dt.datetime(2026, 8, 2, 10, 0),
                    raw_text="the test is flaky on CI",
                    link="https://github.com/example/repo/issues/2",
                ),
            ]
        )


def test_retrieve_matches_keyword():
    _seed()
    with get_session() as session:
        results = retrieve(session, "alice のログインの状況は？")
    assert any(r.who == "alice" for r in results)


def test_retrieve_falls_back_to_recent_when_no_match():
    _seed()
    with get_session() as session:
        results = retrieve(session, "存在しないキーワードxyz123")
    assert len(results) >= 1
    # 直近優先で降順ソートされていること
    assert results[0].when >= results[-1].when
