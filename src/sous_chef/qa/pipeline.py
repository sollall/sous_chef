"""検索・要約・監査ログ記録までを1トランザクションでつなぐパイプライン。

部長向けIF（Slackボット・CLI）はこの関数を呼ぶだけでよい。
"""
from __future__ import annotations

from dataclasses import dataclass

from sous_chef.audit import logger as audit_logger
from sous_chef.db.session import get_session
from sous_chef.qa.llm import answer_question
from sous_chef.qa.rag import retrieve


@dataclass
class AskResult:
    answer: str
    had_unverified_flag: bool


def ask(question: str, *, asked_by: str) -> AskResult:
    with get_session() as session:
        entries = retrieve(session, question)
        result = answer_question(question, entries)
        audit_logger.record(session, asked_by=asked_by, question=question, result=result)
        return AskResult(answer=result.answer, had_unverified_flag=result.had_unverified_flag)
