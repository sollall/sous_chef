"""DBに保存された活動ログに対する検索（将来DBを挟む構成に切り替えたときに使う）。

MVPでは対象データ量が小さいことを前提に、ベクトルDBは使わず
キーワードマッチ＋直近優先のシンプルな検索で「関連ログの絞り込み」を行う。
"""
from __future__ import annotations

from sqlalchemy import or_
from sqlalchemy.orm import Session

from sous_chef.db.models import ActivityLog
from sous_chef.qa.keywords import tokenize


def retrieve(session: Session, question: str, limit: int = 20) -> list[ActivityLog]:
    """質問文からキーワードを抽出し、関連する活動ログを直近優先で返す。

    マッチが無い場合は「直近の状況」を問う質問（例: 今週何があった）を
    想定し、直近の活動ログにフォールバックする。
    """
    tokens = tokenize(question)

    query = session.query(ActivityLog)
    if tokens:
        conditions = [
            or_(
                ActivityLog.who.ilike(f"%{tok}%"),
                ActivityLog.what.ilike(f"%{tok}%"),
                ActivityLog.raw_text.ilike(f"%{tok}%"),
            )
            for tok in tokens
        ]
        matched = (
            query.filter(or_(*conditions)).order_by(ActivityLog.when.desc()).limit(limit).all()
        )
        if matched:
            return matched

    return query.order_by(ActivityLog.when.desc()).limit(limit).all()
