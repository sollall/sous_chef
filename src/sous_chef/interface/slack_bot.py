"""部長向けIF（仕様書 4.5）。Slack Bolt (Socket Mode) で提供する。

- `@sous_chef <質問>` （app_mention）: 部長が状況を照会する
- `/mylog <対象者のGitHubユーザー名>`: 本人が自分についての質問履歴を確認する（仕様書 4.8 透明性）

Socket Mode を使うため、公開エンドポイントの用意なしにローカル/バッチ環境から起動できる。
"""
from __future__ import annotations

import logging
import re

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from sous_chef.audit import logger as audit_logger
from sous_chef.config import settings
from sous_chef.db.session import get_session
from sous_chef.qa.pipeline import ask

logger = logging.getLogger(__name__)

_MENTION_RE = re.compile(r"<@[^>]+>\s*")


def build_app() -> App:
    app = App(token=settings.slack_bot_token)

    @app.event("app_mention")
    def handle_mention(event, say):
        question = _MENTION_RE.sub("", event.get("text", "")).strip()
        if not question:
            say(text="質問内容が空です。例: `@sous_chef 先週のPRの状況は？`", thread_ts=event.get("ts"))
            return

        asked_by = event.get("user", "unknown")
        result = ask(question, asked_by=asked_by)

        prefix = "⚠️ 一部の情報は未検証です。\n\n" if result.had_unverified_flag else ""
        say(text=f"{prefix}{result.answer}", thread_ts=event.get("ts"))

    @app.command("/mylog")
    def handle_mylog(ack, respond, command):
        ack()
        person = command.get("text", "").strip()
        if not person:
            respond("使い方: `/mylog <あなたのGitHubユーザー名>`")
            return

        with get_session() as session:
            entries = audit_logger.for_person(session, person)

        if not entries:
            respond(f"「{person}」についての質問履歴はまだありません。")
            return

        lines = [f"「{person}」についての質問履歴（新しい順、最大{len(entries)}件）:"]
        for e in entries:
            flag = " ⚠️未検証あり" if e.had_unverified_flag else ""
            lines.append(f"- [{e.asked_at.isoformat()}] {e.asked_by}: 「{e.question}」{flag}")
        respond("\n".join(lines))

    return app


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    if not settings.slack_bot_token or not settings.slack_app_token:
        raise SystemExit(
            "SLACK_BOT_TOKEN / SLACK_APP_TOKEN が未設定です。.env を確認してください。"
        )
    app = build_app()
    SocketModeHandler(app, settings.slack_app_token).start()


if __name__ == "__main__":
    main()
