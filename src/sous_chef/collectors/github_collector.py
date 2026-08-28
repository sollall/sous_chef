"""GitHub 収集層（仕様書 4.1, 4.2）。

Issue/PR/コミットを定期取得し、`activity_log` へ正規化して格納する。
冪等性は control_table の run_key ベースのカーソル（前回取得時刻）で担保し、
さらに (source, external_id) の一意制約で重複取り込みを二重に防ぐ。
"""
from __future__ import annotations

import datetime as dt
import logging

from github import Github
from sqlalchemy import select
from sqlalchemy.orm import Session

from sous_chef.config import settings
from sous_chef.db.models import ActivityLog, ControlTable
from sous_chef.db.session import get_session

logger = logging.getLogger(__name__)

# GitHub API の since は分解能が粗いため、取りこぼしを避けて少し余裕を持って遡る
_LOOKBACK = dt.timedelta(minutes=5)
_EPOCH = dt.datetime(2000, 1, 1)


def _naive_utc(value: dt.datetime) -> dt.datetime:
    """PyGithub が返す tz-aware(UTC) datetime を、DB保存・比較用に naive へ揃える。"""
    if value.tzinfo is not None:
        return value.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return value


def _run_key(repo_full_name: str) -> str:
    return f"github:{repo_full_name}"


def _get_cursor(session: Session, run_key: str) -> dt.datetime:
    row = session.get(ControlTable, run_key)
    if row is None or not row.cursor_value:
        return _EPOCH
    return dt.datetime.fromisoformat(row.cursor_value)


def _set_cursor(session: Session, run_key: str, value: dt.datetime) -> None:
    row = session.get(ControlTable, run_key)
    if row is None:
        row = ControlTable(run_key=run_key, cursor_value=value.isoformat())
        session.add(row)
    else:
        row.cursor_value = value.isoformat()


def _upsert_activity(session: Session, entry: ActivityLog) -> None:
    """(source, external_id) が既存なら無視、なければ挿入する（冪等）。

    SQLite/Postgres どちらでも動くよう、DB方言依存の ON CONFLICT は使わず
    事前の存在チェックで実装する（MVP規模のデータ量では十分な性能）。
    """
    exists = session.execute(
        select(ActivityLog.id).where(
            ActivityLog.source == entry.source,
            ActivityLog.external_id == entry.external_id,
        )
    ).first()
    if exists is None:
        session.add(entry)


def collect_repo(repo_full_name: str, *, github_client: Github | None = None) -> int:
    """1リポジトリ分の PR・Issue・コミットを収集する。取り込んだ件数を返す。"""
    client = github_client or Github(settings.github_token)
    repo = client.get_repo(repo_full_name)
    run_key = _run_key(repo_full_name)

    collected = 0
    max_seen = _EPOCH
    with get_session() as session:
        since = _get_cursor(session, run_key) - _LOOKBACK

        for pr in repo.get_pulls(state="all", sort="updated", direction="desc"):
            if pr.updated_at is None:
                continue
            updated_at = _naive_utc(pr.updated_at)
            if updated_at < since:
                break
            what = f"PR #{pr.number} {'マージ' if pr.merged else pr.state}: {pr.title}"
            _upsert_activity(
                session,
                ActivityLog(
                    source="github",
                    external_id=f"{repo_full_name}:pr:{pr.number}:{updated_at.isoformat()}",
                    who=pr.user.login if pr.user else "unknown",
                    what=what,
                    when=updated_at,
                    raw_text=pr.body or "",
                    link=pr.html_url,
                    self_reported_status="merged" if pr.merged else pr.state,
                ),
            )
            collected += 1
            max_seen = max(max_seen, updated_at)

        for issue in repo.get_issues(state="all", sort="updated", direction="desc"):
            if issue.pull_request is not None:
                continue  # PRはget_pullsで別途処理済み
            if issue.updated_at is None:
                continue
            updated_at = _naive_utc(issue.updated_at)
            if updated_at < since:
                break
            what = f"Issue #{issue.number} {issue.state}: {issue.title}"
            _upsert_activity(
                session,
                ActivityLog(
                    source="github",
                    external_id=f"{repo_full_name}:issue:{issue.number}:{updated_at.isoformat()}",
                    who=issue.user.login if issue.user else "unknown",
                    what=what,
                    when=updated_at,
                    raw_text=issue.body or "",
                    link=issue.html_url,
                    self_reported_status=issue.state,
                ),
            )
            collected += 1
            max_seen = max(max_seen, updated_at)

        for commit in repo.get_commits(since=since):
            commit_dt = commit.commit.author.date if commit.commit.author else None
            if commit_dt is None:
                continue
            commit_dt = _naive_utc(commit_dt)
            what = f"commit {commit.sha[:7]}: {commit.commit.message.splitlines()[0]}"
            _upsert_activity(
                session,
                ActivityLog(
                    source="github",
                    external_id=f"{repo_full_name}:commit:{commit.sha}",
                    who=commit.author.login if commit.author else (commit.commit.author.name or "unknown"),
                    what=what,
                    when=commit_dt,
                    raw_text=commit.commit.message,
                    link=commit.html_url,
                    self_reported_status=None,
                ),
            )
            collected += 1
            max_seen = max(max_seen, commit_dt)

        if max_seen > _EPOCH:
            _set_cursor(session, run_key, max_seen)

    logger.info("collected %d activity entries from %s", collected, repo_full_name)
    return collected


def collect_all() -> int:
    """設定済みの全リポジトリを収集する。"""
    total = 0
    client = Github(settings.github_token)
    for repo_full_name in settings.github_repos:
        total += collect_repo(repo_full_name, github_client=client)
    return total
