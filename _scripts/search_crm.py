#!/usr/bin/env python3
"""CLI search interface for the local CRM."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from .crm_database import DEFAULT_DB, embedding_literal, open_db
except ImportError:
    from crm_database import DEFAULT_DB, embedding_literal, open_db


def rows(conn, sql: str, params=()):
    columns = [description[0] for description in conn.execute(sql, params).description]
    return [dict(zip(columns, row)) for row in conn.execute(sql, params).fetchall()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("query")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--semantic", action="store_true")
    args = parser.parse_args()
    conn = open_db(args.db)
    if args.semantic:
        import voyageai

        client = voyageai.Client()
        result = client.embed([args.query], model="voyage-4-large", input_type="query", output_dimension=1024)
        vector = embedding_literal(result.embeddings[0])
        result_rows = rows(conn, """SELECT c.id, c.name, c.source_company, c.source_position,
          vector_distance_cos(e.embedding, vector32(?)) AS distance
          FROM embeddings e JOIN contacts c ON e.entity_type='contact' AND e.entity_id=c.id
          WHERE e.model='voyage-4-large' AND e.dimension=1024
          ORDER BY distance ASC LIMIT ?""", (vector, args.limit))
    else:
        result_rows = rows(conn, """SELECT id, name, source_company, source_position, hotness,
          enrichment_status FROM contacts
          WHERE fts_match(name, source_company, source_position, inferred_seeking, inferred_offering, ?)
          ORDER BY fts_score(name, source_company, source_position, inferred_seeking, inferred_offering, ?) ASC
          LIMIT ?""", (args.query, args.query, args.limit))
    print(json.dumps(result_rows, ensure_ascii=False, indent=2))
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
