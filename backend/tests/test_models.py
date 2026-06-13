from __future__ import annotations

from app import models as _models  # noqa: F401
from app.database import Base


def test_metadata_contains_required_tables() -> None:
    assert "users" in Base.metadata.tables
    assert "managed_links" in Base.metadata.tables
    assert "user_link_permissions" in Base.metadata.tables
    assert "link_daily_reports" in Base.metadata.tables
    assert "sync_jobs" in Base.metadata.tables
