"""sous_chef.config は import 時に環境変数を読むため、他の sous_chef.* を
import する前に DATABASE_URL 等をテスト用に設定する。
"""
from __future__ import annotations

import os
import tempfile

import pytest

_db_fd, _db_path = tempfile.mkstemp(suffix=".db")
os.close(_db_fd)
os.environ["DATABASE_URL"] = f"sqlite:///{_db_path}"
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
os.environ.setdefault("GITHUB_TOKEN", "test-token")

from sous_chef.db.session import init_db  # noqa: E402


@pytest.fixture(autouse=True, scope="session")
def _init_db():
    init_db()
    yield
