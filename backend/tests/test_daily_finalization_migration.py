from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path


def test_migration_preserves_existing_daily_rows_as_finalized(tmp_path: Path) -> None:
    backend_dir = Path(__file__).parents[1]
    database_path = tmp_path / "migration.db"
    env = {
        **os.environ,
        "DATABASE_URL": f"sqlite:///{database_path.as_posix()}",
        "PYTHONPATH": str(backend_dir),
    }

    def migrate(revision: str) -> None:
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", revision],
            cwd=backend_dir,
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )

    migrate("20260731_0008")
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "insert into managed_accounts(id,external_account_key,account_name,status) "
            "values(1,'review','review.com','active')"
        )
        connection.execute(
            "insert into managed_nodes(id,account_id,node_name,report_base_url,node_account_key,status) "
            "values(1,1,'review','https://invalid','review','active')"
        )
        connection.execute(
            "insert into managed_sites(id,account_id,node_id,site_name,status) "
            "values(1,1,1,'review.com','active')"
        )
        connection.execute(
            "insert into account_daily_reports(id,account_id,report_date,responses_served,impressions,clicks,revenue,ecpm) "
            "values(1,1,'2026-08-01',10,9,1,1,111.11)"
        )
        connection.execute(
            "insert into site_daily_reports(id,account_id,node_id,site_id,report_date,responses_served,impressions,clicks,revenue,ecpm) "
            "values(1,1,1,1,'2026-08-01',10,9,1,1,111.11)"
        )

    migrate("head")
    with sqlite3.connect(database_path) as connection:
        assert connection.execute(
            "select is_finalized from account_daily_reports where id=1"
        ).fetchone() == (1,)
        assert connection.execute(
            "select is_finalized from site_daily_reports where id=1"
        ).fetchone() == (1,)
        connection.execute(
            "insert into account_daily_reports(id,account_id,report_date,responses_served,impressions,clicks,revenue,ecpm) "
            "values(2,1,'2026-08-02',1,1,0,0,0)"
        )
        assert connection.execute(
            "select is_finalized from account_daily_reports where id=2"
        ).fetchone() == (0,)
