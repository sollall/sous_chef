"""GitHubから都度ライブ取得する ActivitySource 実装（既定の取得元）。

DBを挟まず、質問のたびに設定済みリポジトリの直近アクティビティ
（PR・Issue・commit、既定で直近 `GITHUB_LOOKBACK_DAYS` 日分）をGitHub APIから取得し、
その場でキーワード絞り込みを行う。

`qa.activity_source.ActivitySource` と同じインターフェースなので、データ量が増えて
毎回のAPI呼び出しがネックになった場合は `ACTIVITY_SOURCE=db` に切り替えることで
`qa.db_source.DbActivitySource`（事前収集したactivity_logテーブルを検索）へ
他の層（qa/llm.py, qa/pipeline.py）を変更せずに差し替えられる。
"""
from __future__ import annotations

import datetime as dt
import logging

from github import Github

from sous_chef.config import settings
from sous_chef.qa.activity_source import ActivityEntry
from sous_chef.qa.keywords import tokenize

logger = logging.getLogger(__name__)


def _naive_utc(value: dt.datetime) -> dt.datetime:
    if value.tzinfo is not None:
        return value.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return value


def _matches(entry: ActivityEntry, tokens: list[str]) -> bool:
    haystack = f"{entry.who} {entry.what} {entry.raw_text}".lower()
    return any(tok.lower() in haystack for tok in tokens)


class GithubLiveSource:
    def __init__(
        self,
        *,
        github_client: Github | None = None,
        lookback_days: int | None = None,
        repos: tuple[str, ...] | None = None,
    ):
        self._client = github_client or Github(settings.github_token)
        self._lookback_days = lookback_days or settings.github_lookback_days
        self._repos = repos if repos is not None else settings.github_repos

    def _fetch_repo(self, repo_full_name: str, since: dt.datetime) -> list[ActivityEntry]:
        repo = self._client.get_repo(repo_full_name)
        entries: list[ActivityEntry] = []

        for pr in repo.get_pulls(state="all", sort="updated", direction="desc"):
            if pr.updated_at is None:
                continue
            updated_at = _naive_utc(pr.updated_at)
            if updated_at < since:
                break
            entries.append(
                ActivityEntry(
                    source="github",
                    who=pr.user.login if pr.user else "unknown",
                    what=f"PR #{pr.number} {'マージ' if pr.merged else pr.state}: {pr.title}",
                    when=updated_at,
                    raw_text=pr.body or "",
                    link=pr.html_url,
                    self_reported_status="merged" if pr.merged else pr.state,
                )
            )

        for issue in repo.get_issues(state="all", sort="updated", direction="desc"):
            if issue.pull_request is not None:
                continue  # PRはget_pullsで別途処理済み
            if issue.updated_at is None:
                continue
            updated_at = _naive_utc(issue.updated_at)
            if updated_at < since:
                break
            entries.append(
                ActivityEntry(
                    source="github",
                    who=issue.user.login if issue.user else "unknown",
                    what=f"Issue #{issue.number} {issue.state}: {issue.title}",
                    when=updated_at,
                    raw_text=issue.body or "",
                    link=issue.html_url,
                    self_reported_status=issue.state,
                )
            )

        for commit in repo.get_commits(since=since):
            commit_dt = commit.commit.author.date if commit.commit.author else None
            if commit_dt is None:
                continue
            commit_dt = _naive_utc(commit_dt)
            entries.append(
                ActivityEntry(
                    source="github",
                    who=commit.author.login if commit.author else (commit.commit.author.name or "unknown"),
                    what=f"commit {commit.sha[:7]}: {commit.commit.message.splitlines()[0]}",
                    when=commit_dt,
                    raw_text=commit.commit.message,
                    link=commit.html_url,
                )
            )

        return entries

    def search(self, question: str, limit: int = 20) -> list[ActivityEntry]:
        since = dt.datetime.utcnow() - dt.timedelta(days=self._lookback_days)

        all_entries: list[ActivityEntry] = []
        for repo_full_name in self._repos:
            try:
                all_entries.extend(self._fetch_repo(repo_full_name, since))
            except Exception:
                logger.exception("failed to fetch activity from %s", repo_full_name)

        all_entries.sort(key=lambda e: e.when, reverse=True)

        tokens = tokenize(question)
        if tokens:
            matched = [e for e in all_entries if _matches(e, tokens)]
            if matched:
                return matched[:limit]

        return all_entries[:limit]
