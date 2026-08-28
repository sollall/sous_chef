"""検索層（仕様書 4.4）。

MVPでは対象データ量が小さいことを前提に、ベクトルDBは使わず
キーワードマッチ＋直近優先のシンプルな検索で「関連ログの絞り込み」を行う。
"""
from __future__ import annotations

import re

from sqlalchemy import or_
from sqlalchemy.orm import Session

from sous_chef.db.models import ActivityLog

# 検索語として使うには短すぎる/一般的すぎるトークンを弾く簡易ストップワード
_STOPWORDS = {"の", "は", "が", "を", "に", "で", "と", "も", "か", "です", "ます", "した", "して"}
_TOKEN_RE = re.compile(r"[A-Za-z0-9_\-\.#]+|[぀-ヿ一-鿿]+")


def _tokenize(question: str) -> list[str]:
    tokens = _TOKEN_RE.findall(question)
    return [t for t in tokens if len(t) >= 2 and t not in _STOPWORDS]


def retrieve(session: Session, question: str, limit: int = 20) -> list[ActivityLog]:
    """質問文からキーワードを抽出し、関連する活動ログを直近優先で返す。

    マッチが無い場合は「直近の状況」を問う質問（例: 今週何があった）を
    想定し、直近の活動ログにフォールバックする。
    """
    tokens = _tokenize(question)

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
