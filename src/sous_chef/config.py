"""環境変数からの設定読み込み。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    github_token: str = field(default_factory=lambda: os.environ.get("GITHUB_TOKEN", ""))
    github_repos: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            r.strip() for r in os.environ.get("GITHUB_REPOS", "").split(",") if r.strip()
        )
    )
    activity_source: str = field(default_factory=lambda: os.environ.get("ACTIVITY_SOURCE", "live"))
    """"live"（既定, DB不要でGitHubから都度取得）または "db"（事前収集したactivity_logを検索）。"""
    github_lookback_days: int = field(
        default_factory=lambda: int(os.environ.get("GITHUB_LOOKBACK_DAYS", "30"))
    )
    anthropic_api_key: str = field(default_factory=lambda: os.environ.get("ANTHROPIC_API_KEY", ""))
    claude_model: str = field(default_factory=lambda: os.environ.get("CLAUDE_MODEL", "claude-sonnet-5"))
    slack_bot_token: str = field(default_factory=lambda: os.environ.get("SLACK_BOT_TOKEN", ""))
    slack_app_token: str = field(default_factory=lambda: os.environ.get("SLACK_APP_TOKEN", ""))
    database_url: str = field(
        default_factory=lambda: os.environ.get("DATABASE_URL", "sqlite:///./sous_chef.db")
    )


settings = Settings()
