#!/usr/bin/env python3
"""Import a user-owned LinkedIn data export into a local Turso CRM."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime
from pathlib import Path

try:
    from .crm_database import DEFAULT_DB, apply_schema, build_search_indexes, open_db, transaction, utc_now
except ImportError:
    from crm_database import DEFAULT_DB, apply_schema, build_search_indexes, open_db, transaction, utc_now

IMPORTER_VERSION = "1"


def normalize(value: str) -> str:
    return " ".join(value.casefold().split())


def parse_date(value: str) -> str | None:
    value = value.strip().strip('"')
    if not value:
        return None
    for fmt in ("%d %b %Y", "%b %Y", "%Y-%m-%d", "%Y/%m/%d %H:%M:%S UTC"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            pass
    return value


def connection_rows(path: Path) -> list[dict[str, str]]:
    """Parse Connections.csv, including LinkedIn's leading Notes preamble."""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("First Name,")), None)
    if start is None:
        raise ValueError(f"Connections header not found in {path}")
    return list(csv.DictReader(lines[start:]))


def _hash_export(export_dir: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(p for p in export_dir.rglob("*") if p.is_file()):
        digest.update(str(path.relative_to(export_dir)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _company(conn, name: str) -> int | None:
    name = name.strip()
    if not name:
        return None
    canonical = normalize(name)
    now = utc_now()
    conn.execute(
        """INSERT INTO companies(canonical_name, display_name, updated_at, created_at)
           VALUES (?, ?, ?, ?)
           ON CONFLICT(canonical_name) DO UPDATE SET display_name=excluded.display_name, updated_at=excluded.updated_at""",
        (canonical, name, now, now),
    )
    return int(conn.execute("SELECT id FROM companies WHERE canonical_name = ?", (canonical,)).fetchone()[0])


def _find_contact(conn, url: str | None, name: str):
    if url:
        row = conn.execute("SELECT id FROM contacts WHERE linkedin_url = ?", (url,)).fetchone()
        if row:
            return row
    return conn.execute(
        "SELECT id FROM contacts WHERE linkedin_url IS NULL AND normalized_name = ?",
        (normalize(name),),
    ).fetchone()


def import_connections(conn, export_dir: Path, stats: dict[str, int]) -> None:
    path = export_dir / "Connections.csv"
    if not path.exists():
        raise FileNotFoundError(f"Required file not found: {path}")
    for row in connection_rows(path):
        name = " ".join(filter(None, (row.get("First Name", "").strip(), row.get("Last Name", "").strip())))
        if not name:
            stats["invalid"] += 1
            continue
        url = row.get("URL", "").strip() or None
        existing = _find_contact(conn, url, name)
        now = utc_now()
        company = row.get("Company", "").strip()
        position = row.get("Position", "").strip()
        email = row.get("Email Address", "").strip()
        connected = parse_date(row.get("Connected On", ""))
        if existing:
            contact_id = existing[0]
            conn.execute(
                """UPDATE contacts SET linkedin_url=COALESCE(linkedin_url, ?),
                   email=CASE WHEN ? <> '' THEN ? ELSE email END,
                   source_company=CASE WHEN ? <> '' THEN ? ELSE source_company END,
                   source_position=CASE WHEN ? <> '' THEN ? ELSE source_position END,
                   connected_on=COALESCE(connected_on, ?), updated_at=? WHERE id=?""",
                (url, email, email, company, company, position, position, connected, now, contact_id),
            )
            stats["updated"] += 1
        else:
            conn.execute(
                """INSERT INTO contacts(linkedin_url, name, normalized_name, email, source_company,
                   source_position, connected_on, updated_at, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (url, name, normalize(name), email, company, position, connected, now, now),
            )
            contact_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            stats["created"] += 1
        company_id = _company(conn, company)
        if company_id:
            conn.execute(
                """INSERT OR IGNORE INTO contact_companies(contact_id, company_id, title, source_company, is_current, source)
                   VALUES (?, ?, ?, ?, 1, 'linkedin_connections')""",
                (contact_id, company_id, position, company),
            )
        stats["connections"] += 1


def import_interactions(conn, export_dir: Path, stats: dict[str, int]) -> None:
    invitation_path = export_dir / "Invitations.csv"
    if invitation_path.exists():
        with invitation_path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                url = (row.get("inviteeProfileUrl") or row.get("inviterProfileUrl") or "").strip()
                contact = conn.execute("SELECT id FROM contacts WHERE linkedin_url = ?", (url,)).fetchone() if url else None
                external_id = f"{row.get('From','')}|{row.get('To','')}|{row.get('Sent At','')}"
                conn.execute(
                    """INSERT OR IGNORE INTO interactions(contact_id, kind, direction, occurred_at, content, source, external_id)
                       VALUES (?, 'invitation', ?, ?, ?, 'linkedin_invitations', ?)""",
                    (contact[0] if contact else None, row.get("Direction", ""), row.get("Sent At", ""), row.get("Message", ""), external_id),
                )
                stats["interactions"] += 1
    messages_path = export_dir / "messages.csv"
    if messages_path.exists():
        with messages_path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                url = (row.get("SENDER PROFILE URL") or "").strip()
                contact = conn.execute("SELECT id FROM contacts WHERE linkedin_url = ?", (url,)).fetchone() if url else None
                external_id = f"{row.get('CONVERSATION ID','')}|{row.get('DATE','')}|{row.get('CONTENT','')[:80]}"
                conn.execute(
                    """INSERT OR IGNORE INTO interactions(contact_id, kind, direction, occurred_at, subject, content, source, external_id)
                       VALUES (?, 'message', ?, ?, ?, ?, 'linkedin_messages', ?)""",
                    (contact[0] if contact else None, row.get("FROM", ""), row.get("DATE", ""), row.get("SUBJECT", ""), row.get("CONTENT", ""), external_id),
                )
                stats["interactions"] += 1


def import_export(export_dir: Path, db: Path) -> dict[str, int]:
    export_dir = export_dir.expanduser().resolve()
    if not export_dir.is_dir():
        raise NotADirectoryError(export_dir)
    source_hash = _hash_export(export_dir)
    conn = open_db(db)
    apply_schema(conn)
    stats = {"created": 0, "updated": 0, "connections": 0, "interactions": 0, "invalid": 0}
    existing = conn.execute(
        "SELECT id FROM import_runs WHERE source_kind='linkedin_export' AND source_hash=? AND status='completed'",
        (source_hash,),
    ).fetchone()
    if existing:
        conn.close()
        return {"skipped": 1, **stats}
    with transaction(conn):
        run_id = conn.execute(
            "INSERT INTO import_runs(source_kind, source_path, source_hash, importer_version, started_at, status) VALUES (?, ?, ?, ?, ?, 'running')",
            ("linkedin_export", str(export_dir), source_hash, IMPORTER_VERSION, utc_now()),
        ).lastrowid
        import_connections(conn, export_dir, stats)
        import_interactions(conn, export_dir, stats)
        conn.execute("UPDATE import_runs SET completed_at=?, status='completed', counts_json=? WHERE id=?", (utc_now(), json.dumps(stats, sort_keys=True), run_id))
    build_search_indexes(conn)
    conn.close()
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export-dir", type=Path, required=True)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--apply", action="store_true", help="Write to the database; otherwise validate only")
    args = parser.parse_args()
    if not args.apply:
        print(json.dumps({"valid": True, "connections_rows": len(connection_rows(args.export_dir / "Connections.csv")), "apply_required": True}, indent=2))
        return 0
    print(json.dumps(import_export(args.export_dir, args.db), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
