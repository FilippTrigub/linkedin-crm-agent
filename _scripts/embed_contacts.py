#!/usr/bin/env python3
"""Generate versioned Voyage embeddings for CRM contacts and companies."""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path

try:
    from .crm_database import DEFAULT_DB, apply_schema, embedding_literal, open_db, transaction, utc_now
except ImportError:
    from crm_database import DEFAULT_DB, apply_schema, embedding_literal, open_db, transaction, utc_now


MODEL = os.environ.get("VOYAGE_MODEL", "voyage-4-large")
DIMENSION = int(os.environ.get("VOYAGE_DIMENSION", "1024"))


def content(row: tuple, kind: str) -> str:
    if kind == "contact":
        _, name, company, position, seeking, offering, status = row
        return "\n".join(filter(None, (name, company, position, seeking, offering, status)))
    _, name, industry, size_stage, description = row
    return "\n".join(filter(None, (name, industry, size_stage, description)))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if not args.apply:
        print("DRY RUN; pass --apply to call Voyage and write embeddings")
        return 0
    import voyageai

    conn = open_db(args.db)
    apply_schema(conn)
    client = voyageai.Client()
    pending: list[tuple[str, int, str]] = []
    for row in conn.execute("SELECT id, name, source_company, source_position, inferred_seeking, inferred_offering, enrichment_status FROM contacts").fetchall():
        text = content(row, "contact")
        digest = hashlib.sha256(text.encode()).hexdigest()
        exists = conn.execute("SELECT 1 FROM embeddings WHERE entity_type='contact' AND entity_id=? AND model=? AND dimension=? AND source_hash=?", (row[0], MODEL, DIMENSION, digest)).fetchone()
        if not exists:
            pending.append(("contact", row[0], text))
    for row in conn.execute("SELECT id, display_name, industry, size_stage, description FROM companies").fetchall():
        text = content(row, "company")
        digest = hashlib.sha256(text.encode()).hexdigest()
        exists = conn.execute("SELECT 1 FROM embeddings WHERE entity_type='company' AND entity_id=? AND model=? AND dimension=? AND source_hash=?", (row[0], MODEL, DIMENSION, digest)).fetchone()
        if not exists:
            pending.append(("company", row[0], text))
    if args.limit:
        pending = pending[:args.limit]
    for start in range(0, len(pending), 1000):
        batch = pending[start:start + 1000]
        response = client.embed([item[2] for item in batch], model=MODEL, input_type="document", output_dimension=DIMENSION, truncation=False)
        with transaction(conn):
            for item, vector in zip(batch, response.embeddings):
                digest = hashlib.sha256(item[2].encode()).hexdigest()
                conn.execute("INSERT INTO embeddings(entity_type, entity_id, source_hash, source_text, provider, model, dimension, token_count, embedding, created_at) VALUES (?, ?, ?, ?, 'voyage', ?, ?, ?, vector32(?), ?)", (item[0], item[1], digest, item[2], MODEL, DIMENSION, 0, embedding_literal(vector), utc_now()))
    print(f"embedded {len(pending)} records")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
