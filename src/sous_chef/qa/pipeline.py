"""検索・要約・監査ログ記録までをつなぐパイプライン。

部長向けIF（Slackボット・CLI）はこの関数を呼ぶだけでよい。
活動ログの取得元（GitHubへのライブ取得 or DB）は `qa.activity_source.get_activity_source()`
で切り替わるが、監査ログ（仕様書4.8）は取得元によらず常にDBへ記録する。
"""
from __future__ import annotations

from dataclasses import dataclass

from sous_chef.audit import logger as audit_logger
from sous_chef.db.session import get_session
from sous_chef.qa.activity_source import get_activity_source
from sous_chef.qa.llm import answer_question


@dataclass
class AskResult:
    answer: str
    had_unverified_flag: bool


def ask(question: str, *, asked_by: str) -> AskResult:
    entries = get_activity_source().search(question)
    result = answer_question(question, entries)

    with get_session() as session:
        audit_logger.record(session, asked_by=asked_by, question=question, result=result)

    return AskResult(answer=result.answer, had_unverified_flag=result.had_unverified_flag)
