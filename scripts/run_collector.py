#!/usr/bin/env python
"""GitHub収集層を1回実行するバッチスクリプト（cron等から定期実行する想定）。"""
from __future__ import annotations

import logging

from sous_chef.collectors.github_collector import collect_all
from sous_chef.db.session import init_db


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    init_db()
    total = collect_all()
    print(f"収集件数: {total}")


if __name__ == "__main__":
    main()
