"""PostgreSQL compatibility adapter for the application's existing SQL API.

The adapter keeps service-level call sites intact while translating the small
SQLite dialect subset found in this repository. It uses psycopg 3, not an ORM.
Every SQL construct belongs in the regression suite before PostgreSQL is
selected for any real application data.
"""
from __future__ import annotations

import re


ID_TABLES = {
    "products", "orders", "order_items", "picking_tasks", "simulation_runs",
    "detection_history", "fulfilment_metrics", "simulation_jobs", "activity_log",
    "experiment_results",
}


class CompatibleRow(dict):
    """Mapping row compatible with both SQLite row key and integer indexing."""
    def __getitem__(self, key):
        if isinstance(key, int):
            try:
                return tuple(self.values())[key]
            except IndexError:
                raise IndexError(key) from None
        return super().__getitem__(key)


class Cursor:
    def __init__(self, cursor, returned_id=False):
        self._cursor = cursor
        self._returned_id = returned_id
        self._lastrowid = _UNSET

    @property
    def rowcount(self):
        return self._cursor.rowcount

    @property
    def lastrowid(self):
        if self._lastrowid is _UNSET:
            self._lastrowid = None
            if self._returned_id:
                row = self._cursor.fetchone()
                if row:
                    self._lastrowid = row["id"]
        return self._lastrowid

    def fetchone(self):
        row = self._cursor.fetchone()
        return CompatibleRow(row) if row is not None else None

    def fetchall(self):
        return [CompatibleRow(row) for row in self._cursor.fetchall()]

    def __iter__(self):
        for row in self._cursor:
            yield CompatibleRow(row)


_UNSET = object()


def translate_sql(sql: str) -> tuple[str, bool]:
    """Translate the reviewed SQLite statement subset to PostgreSQL SQL."""
    statement = str(sql).strip()
    statement = re.sub(r"^\s*BEGIN\s+IMMEDIATE\s*;?\s*$", "BEGIN", statement, flags=re.I)
    statement = re.sub(r"datetime\('now'\s*,\s*'-2 seconds'\)", "(CURRENT_TIMESTAMP - INTERVAL '2 seconds')", statement, flags=re.I)
    statement = re.sub(r"date\('now'\s*,\s*\?\)", "((CURRENT_DATE + %s::interval)::date)", statement, flags=re.I)
    statement = re.sub(r"date\('now'\)", "CURRENT_DATE", statement, flags=re.I)
    statement = re.sub(r"date\((COALESCE\(.*?\))\)", r"CAST(\1 AS DATE)", statement, flags=re.I)
    statement = re.sub(r"\bMAX\(\s*0\s*,\s*battery_pct\s*-\s*\?\s*\)", "GREATEST(0,battery_pct-?)", statement, flags=re.I)
    ignore = bool(re.match(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO\b", statement, flags=re.I))
    statement = re.sub(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO\b", "INSERT INTO", statement, flags=re.I)
    insert = re.match(r"^\s*INSERT\s+INTO\s+([a-z_][a-z0-9_]*)\b", statement, flags=re.I)
    returned_id = bool(insert and insert.group(1).lower() in ID_TABLES and not re.search(r"\bRETURNING\b", statement, re.I))
    if ignore:
        statement = statement.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"
    if returned_id:
        statement = statement.rstrip().rstrip(";") + " RETURNING id"
    statement = statement.replace("?", "%s")
    return statement, returned_id


class Connection:
    def __init__(self, connection):
        self._connection = connection

    def execute(self, sql, parameters=()):
        statement, returned_id = translate_sql(sql)
        cursor = self._connection.cursor()
        cursor.execute(statement, tuple(parameters or ()))
        return Cursor(cursor, returned_id)

    def executemany(self, sql, rows):
        statement, _ = translate_sql(sql)
        statement = re.sub(r"\s+RETURNING\s+id$", "", statement, flags=re.I)
        cursor = self._connection.cursor()
        cursor.executemany(statement, rows)
        return Cursor(cursor)

    def executescript(self, sql):
        for statement in (part.strip() for part in sql.split(";")):
            if statement:
                self.execute(statement)

    def commit(self):
        self._connection.commit()

    def rollback(self):
        self._connection.rollback()

    def close(self):
        self._connection.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type is None:
                self.commit()
            else:
                self.rollback()
        finally:
            self.close()
        return False


def connect(database_url: str, timeout: int = 15) -> Connection:
    if not database_url:
        raise ValueError("DATABASE_URL is required for PostgreSQL mode.")
    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError as exc:
        raise RuntimeError("PostgreSQL support is optional; install requirements-cloud.txt.") from exc
    # Require TLS, and prefer hostname verification for RDS. A caller can
    # supply sslrootcert in the URL when the platform CA bundle needs it.
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
    parts = urlsplit(database_url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    sslmode = query.get("sslmode", "verify-full")
    if sslmode not in {"verify-full", "verify-ca", "require"}:
        raise ValueError("PostgreSQL cloud connections require TLS (sslmode=verify-full, verify-ca, or require).")
    query["sslmode"] = sslmode
    secure_url = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))
    return Connection(psycopg.connect(secure_url, connect_timeout=int(timeout), row_factory=dict_row))
