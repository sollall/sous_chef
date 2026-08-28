"""正規化テーブル定義（仕様書 4.3, 4.8）。

MVPでは Snowflake の代わりに軽量DB（SQLite/Postgres）を使うが、
将来 Snowflake へ移行しやすいようスキーマは素直な正規化形に保つ。
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class ControlTable(Base):
    """収集層の冪等性を担保するカーソル管理テーブル（仕様書 4.2）。"""

    __tablename__ = "control_table"

    run_key: Mapped[str] = mapped_column(String(255), primary_key=True)
    cursor_value: Mapped[str] = mapped_column(String(255), default="")
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime, default=dt.datetime.utcnow, onupdate=dt.datetime.utcnow
    )


class ActivityLog(Base):
    """人単位のアクティビティテーブル（仕様書 4.1, 4.3）。"""

    __tablename__ = "activity_log"
    __table_args__ = (UniqueConstraint("source", "external_id", name="uq_activity_source_external_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(50))
    """収集元ツール種別。MVPでは 'github' のみ。"""
    external_id: Mapped[str] = mapped_column(String(255))
    """ソース内で一意なID（例: 'github:owner/repo:pr:12'）。重複取り込み防止に使う。"""
    who: Mapped[str] = mapped_column(String(255))
    what: Mapped[str] = mapped_column(Text)
    when: Mapped[dt.datetime] = mapped_column(DateTime)
    raw_text: Mapped[str] = mapped_column(Text)
    link: Mapped[str] = mapped_column(String(1000))

    self_reported_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    """本人（またはエージェント）の自己申告ステータス（仕様書 4.3）。"""
    verified_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    """検証ゲート通過後の実態ステータス（仕様書 4.3, 4.6）。MVPでは検証ゲート未実装のため常にNULL。"""

    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=dt.datetime.utcnow)


class AuditLog(Base):
    """質問・回答の監査ログ（仕様書 4.8）。本人にも公開する前提で保存する。"""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    asked_by: Mapped[str] = mapped_column(String(255))
    """質問者（部長）を表す識別子。SlackのユーザーIDまたは表示名。"""
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    targets: Mapped[str] = mapped_column(Text, default="")
    """回答の根拠として参照されたログの `who` 一覧（カンマ区切り）。当人向け公開の絞り込みに使う。"""
    had_unverified_flag: Mapped[bool] = mapped_column(default=False)
    asked_at: Mapped[dt.datetime] = mapped_column(DateTime, default=dt.datetime.utcnow)
