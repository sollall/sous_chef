"""監査ログ（仕様書 4.8）。

部長が「誰に」「何を」質問したかを記録し、実務担当者本人にも公開する。
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from sous_chef.db.models import AuditLog
from sous_chef.qa.llm import QAResult


def record(session: Session, *, asked_by: str, question: str, result: QAResult) -> AuditLog:
    entry = AuditLog(
        asked_by=asked_by,
        question=question,
        answer=result.answer,
        targets=",".join(result.targets),
        had_unverified_flag=result.had_unverified_flag,
    )
    session.add(entry)
    session.flush()
    return entry


def for_person(session: Session, person: str, limit: int = 50) -> list[AuditLog]:
    """本人（who）が対象に含まれる質問履歴を、本人への透明性公開のために返す。"""
    rows = (
        session.query(AuditLog)
        .filter(AuditLog.targets.ilike(f"%{person}%"))
        .order_by(AuditLog.asked_at.desc())
        .limit(limit)
        .all()
    )
    return [r for r in rows if person in r.targets.split(",")]
