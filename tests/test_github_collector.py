from __future__ import annotations

import datetime as dt
from types import SimpleNamespace

from sqlalchemy import select

from sous_chef.collectors.github_collector import collect_repo
from sous_chef.db.models import ActivityLog
from sous_chef.db.session import get_session

REPO_NAME = "example/repo"


class FakeRepo:
    def __init__(self):
        self._pr = SimpleNamespace(
            number=1,
            merged=True,
            state="closed",
            title="fix login bug",
            user=SimpleNamespace(login="alice"),
            body="fixed it",
            html_url="https://github.com/example/repo/pull/1",
            updated_at=dt.datetime(2026, 8, 1, 10, 0, tzinfo=dt.timezone.utc),
        )
        self._issue = SimpleNamespace(
            number=2,
            pull_request=None,
            state="open",
            title="flaky test",
            user=SimpleNamespace(login="bob"),
            body="flaky on CI",
            html_url="https://github.com/example/repo/issues/2",
            updated_at=dt.datetime(2026, 8, 2, 10, 0, tzinfo=dt.timezone.utc),
        )
        commit_author = SimpleNamespace(date=dt.datetime(2026, 8, 3, 10, 0, tzinfo=dt.timezone.utc), name="carol")
        self._commit = SimpleNamespace(
            sha="abc1234",
            author=SimpleNamespace(login="carol"),
            commit=SimpleNamespace(author=commit_author, message="add feature"),
            html_url="https://github.com/example/repo/commit/abc1234",
        )

    def get_pulls(self, state="all", sort="updated", direction="desc"):
        return [self._pr]

    def get_issues(self, state="all", sort="updated", direction="desc"):
        return [self._issue, self._pr]  # PRはissueとしても列挙されうるが pull_request!=None なのでスキップされるべき

    def get_commits(self, since=None):
        return [self._commit]


class FakeGithub:
    def __init__(self, repo: FakeRepo):
        self._repo = repo

    def get_repo(self, full_name: str):
        assert full_name == REPO_NAME
        return self._repo


def test_collect_repo_is_idempotent():
    fake_repo = FakeRepo()
    fake_repo._pr.pull_request = "sentinel"  # get_issuesで列挙された際にPRとして除外されるようにする

    client = FakeGithub(fake_repo)

    first = collect_repo(REPO_NAME, github_client=client)
    assert first == 3  # PR 1件 + Issue 1件 + commit 1件

    with get_session() as session:
        rows = session.execute(select(ActivityLog).where(ActivityLog.source == "github")).scalars().all()
    assert len(rows) == 3
    assert {r.who for r in rows} == {"alice", "bob", "carol"}

    # 2回目の実行でも重複が増えないこと（冪等性）
    collect_repo(REPO_NAME, github_client=client)
    with get_session() as session:
        rows_after = session.execute(select(ActivityLog).where(ActivityLog.source == "github")).scalars().all()
    assert len(rows_after) == 3
