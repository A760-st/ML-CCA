"""Explicit, isolated SQLite-to-PostgreSQL migration and verification helpers.

Remote targets are deliberately refused by this helper. Use a disposable local
PostgreSQL database for rehearsal; production migration requires a separately
reviewed and approved runbook.
"""
from __future__ import annotations

from pathlib import Path
import sqlite3
from datetime import datetime, timezone
from urllib.parse import urlsplit

from backend.database import SCHEMA, _postgres_schema
from backend.postgres_support import connect as connect_postgres


TABLE_ORDER = (
    "products", "inventory", "orders", "robots", "order_items", "picking_tasks",
    "simulation_runs", "detection_history", "fulfilment_metrics",
    "simulation_state", "robot_runtime", "simulation_jobs", "dynamic_obstacles",
    "activity_log", "order_runtime", "experiment_results",
)


def _local_postgres_host(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return host in {"localhost", "127.0.0.1", "::1"}


def migrate_sqlite_to_postgres(source: Path | str, target_url: str) -> dict:
    """Copy a SQLite snapshot into a new, empty local PostgreSQL database.

    The source is opened read-only. The target must be localhost and empty.
    All target DDL and data inserts share one transaction and roll back on any
    count or constraint failure. Neither source files nor production targets
    are modified by the migration helper.
    """
    source = Path(source).resolve()
    if not source.is_file():
        raise FileNotFoundError(f"SQLite source database does not exist: {source}")
    if not _local_postgres_host(target_url):
        raise ValueError("Remote PostgreSQL migration is disabled; rehearse with a disposable localhost database.")
    sqlite_con = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True)
    sqlite_con.row_factory = sqlite3.Row
    pg = connect_postgres(target_url)
    try:
        sqlite_con.execute("BEGIN")
        pg.executescript(_postgres_schema())
        existing = {table: pg.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"] for table in TABLE_ORDER}
        if any(existing.values()):
            raise ValueError("PostgreSQL target is not empty; no data was copied.")
        expected = {}
        for table in TABLE_ORDER:
            source_exists = sqlite_con.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
            ).fetchone()
            if not source_exists:
                raise ValueError(f"SQLite source is missing required table {table}.")
            columns = [row["name"] for row in sqlite_con.execute(f"PRAGMA table_info({table})")]
            rows = sqlite_con.execute(f"SELECT * FROM {table}").fetchall()
            expected[table] = len(rows)
            if rows:
                names = ",".join(columns)
                placeholders = ",".join("?" for _ in columns)
                timestamp_columns={"created_at","updated_at","completed_at"}
                prepared=[]
                for row in rows:
                    values=list(row)
                    for index,column in enumerate(columns):
                        value=values[index]
                        if column in timestamp_columns and isinstance(value,str):
                            try:
                                stamp=datetime.fromisoformat(value.replace("Z","+00:00"))
                                values[index]=stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)
                            except ValueError:
                                raise ValueError(f"Unrecognized timestamp format in {table}.{column}; target transaction will be rolled back.")
                    prepared.append(tuple(values))
                pg.executemany(f"INSERT INTO {table} ({names}) VALUES ({placeholders})",
                               prepared)
        # Align every serial sequence to preserved primary keys.
        for table in TABLE_ORDER:
            if expected[table] and table in {
                "products", "orders", "order_items", "picking_tasks", "simulation_runs",
                "detection_history", "fulfilment_metrics", "simulation_jobs", "activity_log",
                "experiment_results",
            }:
                pg.execute(
                    "SELECT setval(pg_get_serial_sequence(%s,%s)::regclass, (SELECT MAX(id) FROM " + table + "), true)",
                    (table, "id"),
                )
        pg.execute("SET CONSTRAINTS ALL IMMEDIATE")
        actual = {table: pg.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"] for table in TABLE_ORDER}
        if actual != expected:
            raise RuntimeError(f"Migration row count verification failed: expected {expected}, got {actual}.")
        fk_errors = pg.execute("""SELECT COUNT(*) AS n
            FROM information_schema.table_constraints
            WHERE constraint_type='FOREIGN KEY' AND table_schema=current_schema()""").fetchone()["n"]
        if fk_errors < 1:
            raise RuntimeError("PostgreSQL schema verification found no foreign-key constraints.")
        pg.commit()
        return {"source": str(source), "target_host": "localhost", "row_counts": actual,
                "foreign_key_constraints": int(fk_errors), "verified": True}
    except Exception:
        pg.rollback()
        raise
    finally:
        sqlite_con.close()
        pg.close()


def compare_database_row_counts(sqlite_path: Path | str, postgres_url: str) -> dict:
    """Read-only row-count comparison; refuses non-local PostgreSQL targets."""
    if not _local_postgres_host(postgres_url):
        raise ValueError("Remote database verification is disabled in the local rehearsal helper.")
    source = sqlite3.connect(f"file:{Path(sqlite_path).resolve().as_posix()}?mode=ro", uri=True)
    source.row_factory = sqlite3.Row
    target = connect_postgres(postgres_url)
    try:
        expected = {t: source.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLE_ORDER}
        actual = {t: target.execute(f"SELECT COUNT(*) AS n FROM {t}").fetchone()["n"] for t in TABLE_ORDER}
        return {"sqlite": expected, "postgres": actual, "match": expected == actual}
    finally:
        source.close()
        target.close()
