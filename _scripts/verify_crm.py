#!/usr/bin/env python3
"""Validate basic invariants of a local LinkedIn CRM database."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from .crm_database import DEFAULT_DB, open_db
except ImportError:
    from crm_database import DEFAULT_DB, open_db


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    conn = open_db(args.db)
    actual = {
        "contacts": conn.execute("SELECT count(*) FROM contacts").fetchone()[0],
        "companies": conn.execute("SELECT count(*) FROM companies").fetchone()[0],
        "deals": conn.execute("SELECT count(*) FROM deals").fetchone()[0],
        "notes": conn.execute("SELECT count(*) FROM notes").fetchone()[0],
        "interactions": conn.execute("SELECT count(*) FROM interactions").fetchone()[0],
        "founder_search_hits": conn.execute("SELECT count(*) FROM contacts WHERE fts_match(name, source_company, source_position, inferred_seeking, inferred_offering, 'founder')").fetchone()[0],
        "vector_columns": conn.execute("SELECT count(*) FROM pragma_table_info('embeddings') WHERE name='embedding'").fetchone()[0],
    }
    print(json.dumps({"database": actual}, indent=2))
    conn.close()
    if actual["contacts"] == 0 or actual["vector_columns"] != 1:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
