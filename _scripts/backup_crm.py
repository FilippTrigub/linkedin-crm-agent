#!/usr/bin/env python3
"""Create and restore portable SQL backups using the Turso CLI."""

from __future__ import annotations

import argparse
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

try:
    from .crm_database import DEFAULT_DB
except ImportError:
    from crm_database import DEFAULT_DB


def snapshot(db: Path, output: Path) -> None:
    """Checkpoint WAL and copy the native Turso file as a faithful backup."""
    from crm_database import open_db

    conn = open_db(db)
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    conn.close()
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(db, output)


def restore(backup: Path, db: Path) -> None:
    db.parent.mkdir(parents=True, exist_ok=True)
    db.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(backup, db)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("create", "restore"))
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--backups", type=Path, default=DEFAULT_DB.parent.parent / "backups")
    parser.add_argument("--backup", type=Path)
    args = parser.parse_args()
    if args.command == "create":
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        target = args.backup or args.backups / f"crm-{stamp}.db"
        snapshot(args.db, target)
        print(target)
    else:
        if not args.backup:
            parser.error("restore requires --backup")
        restore(args.backup, args.db)
        print(args.db)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
