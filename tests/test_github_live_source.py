from __future__ import annotations

import datetime as dt
from types import SimpleNamespace

from sous_chef.collectors.github_live_source import GithubLiveSource

REPO_NAME = "example/repo"


class FakeRepo:
    def __init__(self):
        now = dt.datetime.now(dt.timezone.utc)
        self._pr = SimpleNamespace(
            number=1,
            merged=True,
            state="closed",
            title="fix login bug",
            user=SimpleNamespace(login="alice"),
            body="fixed it",
            html_url="https://github.com/example/repo/pull/1",
            updated_at=now - dt.timedelta(days=1),
            pull_request="sentinel",
        )
        self._issue = SimpleNamespace(
            number=2,
            pull_request=None,
            state="open",
            title="flaky test",
            user=SimpleNamespace(login="bob"),
            body="flaky on CI",
            html_url="https://github.com/example/repo/issues/2",
            updated_at=now - dt.timedelta(days=2),
        )
        commit_author = SimpleNamespace(date=now - dt.timedelta(days=3), name="carol")
        self._commit = SimpleNamespace(
            sha="abc1234",
            author=SimpleNamespace(login="carol"),
            commit=SimpleNamespace(author=commit_author, message="add feature"),
            html_url="https://github.com/example/repo/commit/abc1234",
        )

    def get_pulls(self, state="all", sort="updated", direction="desc"):
        return [self._pr]

    def get_issues(self, state="all", sort="updated", direction="desc"):
        return [self._issue, self._pr]

    def get_commits(self, since=None):
        return [self._commit]


class FakeGithub:
    def __init__(self, repo: FakeRepo):
        self._repo = repo

    def get_repo(self, full_name: str):
        assert full_name == REPO_NAME
        return self._repo


def _source() -> GithubLiveSource:
    return GithubLiveSource(
        github_client=FakeGithub(FakeRepo()), lookback_days=30, repos=(REPO_NAME,)
    )


def test_search_matches_keyword_without_db():
    source = _source()
    results = source.search("alice のログインの状況は？")
    assert any(e.who == "alice" for e in results)
    assert all(e.source == "github" for e in results)


def test_search_falls_back_to_recent_when_no_match():
    source = _source()
    results = source.search("存在しないキーワードxyz123")
    assert len(results) == 3  # PR 1件 + Issue 1件 + commit 1件
    assert results[0].when >= results[-1].when
