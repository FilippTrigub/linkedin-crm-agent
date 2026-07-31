"""Small DB-API wrapper for the local Turso CRM database."""

from __future__ import annotations

import hashlib
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Sequence


DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "crm.db"
SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schema"


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def open_db(path: Path = DEFAULT_DB):
    """Open Turso, deliberately refusing to silently use a different engine."""
    try:
        import turso
    except ImportError as exc:  # pragma: no cover - depends on local environment
        raise RuntimeError("Install pyturso before opening the CRM database") from exc
    path.parent.mkdir(parents=True, exist_ok=True)
    # Turso gates its FTS index method behind this explicit feature flag.
    # Ordinary B-tree indexes and native vector functions remain available.
    return turso.connect(str(path), experimental_features="index_method")


def apply_schema(conn, schema_dir: Path = SCHEMA_DIR) -> None:
    migrations = sorted(schema_dir.glob("*.sql"))
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations "
        "(version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
    )
    applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations").fetchall()}
    for migration in migrations:
        if migration.name in applied:
            continue
        sql = migration.read_text(encoding="utf-8")
        try:
            conn.executescript(sql)
        except AttributeError:
            raise RuntimeError("The installed Turso driver lacks executescript()")
        conn.execute(
            "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
            (migration.name, utc_now()),
        )
        conn.commit()


def build_search_indexes(conn) -> None:
    """Build expensive FTS indexes after bulk imports, not row-by-row."""
    statements = (
        "CREATE INDEX IF NOT EXISTS contact_search_fts ON contacts USING fts (name, source_company, source_position, inferred_seeking, inferred_offering)",
        "CREATE INDEX IF NOT EXISTS company_search_fts ON companies USING fts (display_name, industry, size_stage, description)",
        "CREATE INDEX IF NOT EXISTS note_search_fts ON notes USING fts (body)",
    )
    for statement in statements:
        conn.execute(statement)
    conn.commit()


@contextmanager
def transaction(conn) -> Iterator[Any]:
    try:
        conn.execute("BEGIN")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def scalar(conn, sql: str, params: Sequence[Any] = ()) -> Any:
    row = conn.execute(sql, params).fetchone()
    return row[0] if row else None


def upsert_tag(conn, name: str) -> int:
    conn.execute("INSERT OR IGNORE INTO tags(name) VALUES (?)", (name,))
    return int(scalar(conn, "SELECT id FROM tags WHERE name = ?", (name,)))


def backup_marker(conn, reason: str) -> None:
    """Record the intent; backup_crm.py creates the portable dump."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS backup_events "
        "(id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, reason TEXT NOT NULL)",
    )
    conn.execute("INSERT INTO backup_events(created_at, reason) VALUES (?, ?)", (utc_now(), reason))


def embedding_literal(values: Sequence[float]) -> str:
    # Turso's vector32() accepts JSON text and keeps the insert parameterized.
    import json

    return json.dumps([float(value) for value in values], separators=(",", ":"))
