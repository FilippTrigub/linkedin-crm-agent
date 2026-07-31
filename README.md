# LinkedIn CRM Agent

Convert your own LinkedIn data export into a local Turso CRM that can be searched by humans or agents. The base import and keyword search are local and require no API key. Voyage embeddings are optional.

## Privacy boundary

This repository contains code only. Never commit LinkedIn exports, a populated database, backups, embeddings, logs, or `.env` files. LinkedIn exports contain personal data; you are responsible for handling them lawfully and securely. Optional enrichment and embedding commands send selected CRM text to the providers you configure.

## Quickstart

```bash
uv venv .venv
uv pip install --python .venv/bin/python -e '.[test]'

.venv/bin/python -m _scripts.migrate_crm \
  --export-dir /path/to/LinkedInExport \
  --db data/crm.db --apply

.venv/bin/python _scripts/verify_crm.py --db data/crm.db
.venv/bin/python _scripts/search_crm.py 'founder in artificial intelligence' --db data/crm.db
```

LinkedIn's `Connections.csv` is required. `Invitations.csv` and `messages.csv` are imported when present. The importer understands the notes preamble in standard LinkedIn exports. Rows without a usable name are reported as invalid and skipped.

Imports are content-addressed and idempotent: repeating the same export does not create duplicate records. A new export is recorded as a separate import run.

## Optional embeddings

Copy `.env.example` to `.env`, set `VOYAGE_API_KEY`, and run:

```bash
.venv/bin/python _scripts/embed_contacts.py --db data/crm.db --apply
.venv/bin/python _scripts/search_crm.py 'people interested in AI partnerships' --semantic --db data/crm.db
```

## Profession network export

```bash
.venv/bin/python _scripts/export_profession_graph.py --db data/crm.db
```

The graph groups contacts using the existing `role_function` enrichment taxonomy, falls back to deterministic title matching, and links profession groups that share current companies. The generated `exports/profession-network.html` file is ignored by Git.

## Backup and agent access

```bash
.venv/bin/python _scripts/backup_crm.py create --db data/crm.db
tursodb --experimental-index-method data/crm.db --mcp
```

Backups are local checkpointed database snapshots. Keep them outside Git and test restores regularly.

## Development

```bash
.venv/bin/pytest -q
```

CI should use only the synthetic fixture in `tests/fixtures`; it must not call external providers.
