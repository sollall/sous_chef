"""質問文からの簡易キーワード抽出。DB検索・ライブ取得どちらの検索実装からも使う。"""
from __future__ import annotations

import re

# 検索語として使うには短すぎる/一般的すぎるトークンを弾く簡易ストップワード
_STOPWORDS = {"の", "は", "が", "を", "に", "で", "と", "も", "か", "です", "ます", "した", "して"}
_TOKEN_RE = re.compile(r"[A-Za-z0-9_\-\.#]+|[぀-ヿ一-鿿]+")


def tokenize(question: str) -> list[str]:
    tokens = _TOKEN_RE.findall(question)
    return [t for t in tokens if len(t) >= 2 and t not in _STOPWORDS]
