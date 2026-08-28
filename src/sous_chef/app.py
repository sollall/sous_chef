"""収集バッチをHTTP経由でも起動できるようにする薄いFastAPIラッパー。

既存のAzure Functions（Flex Consumption）等、外部スケジューラからの
定期呼び出し先として利用する想定（仕様書 4.2）。
"""
from __future__ import annotations

from fastapi import FastAPI

from sous_chef.collectors.github_collector import collect_all
from sous_chef.db.session import init_db

app = FastAPI(title="sous_chef", description="中間管理層代替システム MVP")


@app.on_event("startup")
def _startup() -> None:
    init_db()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/collect")
def collect() -> dict[str, int]:
    """業務ログ収集を1回実行する（外部スケジューラからの定期呼び出し用）。"""
    return {"collected": collect_all()}
