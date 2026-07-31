PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_migrations (
  version TEXT PRIMARY KEY,
  applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS contacts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  linkedin_url TEXT UNIQUE,
  name TEXT NOT NULL,
  normalized_name TEXT NOT NULL,
  email TEXT NOT NULL DEFAULT '',
  source_company TEXT NOT NULL DEFAULT '',
  source_position TEXT NOT NULL DEFAULT '',
  connected_on TEXT,
  category TEXT NOT NULL DEFAULT 'connector',
  hotness TEXT NOT NULL DEFAULT 'cold',
  last_contact TEXT,
  next_action TEXT,
  role_function TEXT NOT NULL DEFAULT '',
  seniority TEXT NOT NULL DEFAULT '',
  inferred_seeking TEXT NOT NULL DEFAULT '',
  inferred_offering TEXT NOT NULL DEFAULT '',
  enrichment_status TEXT NOT NULL DEFAULT '',
  enriched_at TEXT,
  updated_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS companies (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  canonical_name TEXT NOT NULL UNIQUE,
  display_name TEXT NOT NULL,
  website TEXT NOT NULL DEFAULT '',
  industry TEXT NOT NULL DEFAULT '',
  size_stage TEXT NOT NULL DEFAULT '',
  category TEXT NOT NULL DEFAULT 'prospect',
  stage TEXT NOT NULL DEFAULT 'lead',
  enrichment_status TEXT NOT NULL DEFAULT '',
  enriched_at TEXT,
  description TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS contact_companies (
  contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
  title TEXT NOT NULL DEFAULT '',
  source_company TEXT NOT NULL DEFAULT '',
  is_current INTEGER NOT NULL DEFAULT 1,
  started_on TEXT,
  finished_on TEXT,
  source TEXT NOT NULL DEFAULT 'linkedin_connections',
  PRIMARY KEY (contact_id, company_id, title)
);

CREATE TABLE IF NOT EXISTS interactions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  contact_id INTEGER REFERENCES contacts(id) ON DELETE CASCADE,
  company_id INTEGER REFERENCES companies(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  direction TEXT NOT NULL DEFAULT '',
  occurred_at TEXT,
  subject TEXT NOT NULL DEFAULT '',
  content TEXT NOT NULL DEFAULT '',
  external_id TEXT,
  source TEXT NOT NULL,
  UNIQUE(source, external_id)
);

CREATE TABLE IF NOT EXISTS notes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  contact_id INTEGER REFERENCES contacts(id) ON DELETE CASCADE,
  company_id INTEGER REFERENCES companies(id) ON DELETE CASCADE,
  deal_id INTEGER,
  kind TEXT NOT NULL,
  body TEXT NOT NULL,
  source_path TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tags (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS contact_tags (
  contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
  PRIMARY KEY (contact_id, tag_id)
);

CREATE TABLE IF NOT EXISTS company_tags (
  company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
  tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
  PRIMARY KEY (company_id, tag_id)
);

CREATE TABLE IF NOT EXISTS deals (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT '',
  body TEXT NOT NULL DEFAULT '',
  source_path TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS deal_contacts (
  deal_id INTEGER NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
  contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  PRIMARY KEY (deal_id, contact_id)
);

CREATE TABLE IF NOT EXISTS deal_companies (
  deal_id INTEGER NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
  company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
  PRIMARY KEY (deal_id, company_id)
);

CREATE TABLE IF NOT EXISTS enrichment_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  provider TEXT NOT NULL,
  model TEXT NOT NULL DEFAULT '',
  kind TEXT NOT NULL,
  started_at TEXT NOT NULL,
  completed_at TEXT,
  status TEXT NOT NULL,
  error TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS contact_enrichments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  run_id INTEGER REFERENCES enrichment_runs(id),
  role_function TEXT NOT NULL DEFAULT '',
  seniority TEXT NOT NULL DEFAULT '',
  inferred_seeking TEXT NOT NULL DEFAULT '',
  inferred_offering TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL,
  input_text TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS company_enrichments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
  run_id INTEGER REFERENCES enrichment_runs(id),
  industry TEXT NOT NULL DEFAULT '',
  size_stage TEXT NOT NULL DEFAULT '',
  description TEXT NOT NULL DEFAULT '',
  confidence TEXT NOT NULL DEFAULT 'none',
  status TEXT NOT NULL,
  source_json TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS embeddings (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  entity_type TEXT NOT NULL,
  entity_id INTEGER NOT NULL,
  source_hash TEXT NOT NULL,
  source_text TEXT NOT NULL,
  provider TEXT NOT NULL,
  model TEXT NOT NULL,
  dimension INTEGER NOT NULL,
  token_count INTEGER NOT NULL DEFAULT 0,
  embedding F32_BLOB(1024) NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(entity_type, entity_id, model, dimension, source_hash)
);

CREATE INDEX IF NOT EXISTS contacts_name_idx ON contacts(normalized_name);
CREATE INDEX IF NOT EXISTS contacts_hotness_idx ON contacts(hotness, last_contact);
CREATE INDEX IF NOT EXISTS contacts_company_idx ON contacts(source_company);
CREATE INDEX IF NOT EXISTS companies_name_idx ON companies(canonical_name);
CREATE INDEX IF NOT EXISTS interaction_contact_idx ON interactions(contact_id, occurred_at);
CREATE INDEX IF NOT EXISTS embedding_entity_idx ON embeddings(entity_type, entity_id);
