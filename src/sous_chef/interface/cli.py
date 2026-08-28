"""Slack無しで動作確認するための簡易CLI（仕様書4.5「簡易チャットUI」）。"""
from __future__ import annotations

import argparse

from sous_chef.audit import logger as audit_logger
from sous_chef.db.session import get_session, init_db
from sous_chef.qa.pipeline import ask


def main() -> None:
    parser = argparse.ArgumentParser(description="sous_chef 簡易チャットUI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    ask_parser = sub.add_parser("ask", help="部長として質問する")
    ask_parser.add_argument("question")
    ask_parser.add_argument("--as", dest="asked_by", default="manager")

    log_parser = sub.add_parser("mylog", help="本人として自分についての質問履歴を見る")
    log_parser.add_argument("person")

    args = parser.parse_args()
    init_db()

    if args.cmd == "ask":
        result = ask(args.question, asked_by=args.asked_by)
        if result.had_unverified_flag:
            print("⚠️ 一部の情報は未検証です。\n")
        print(result.answer)
    elif args.cmd == "mylog":
        with get_session() as session:
            entries = audit_logger.for_person(session, args.person)
        if not entries:
            print(f"「{args.person}」についての質問履歴はまだありません。")
            return
        for e in entries:
            flag = " ⚠️未検証あり" if e.had_unverified_flag else ""
            print(f"[{e.asked_at.isoformat()}] {e.asked_by}: 「{e.question}」{flag}")


if __name__ == "__main__":
    main()
