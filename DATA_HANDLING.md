# Data handling

The repository is intended to contain code and synthetic fixtures only. Keep real LinkedIn exports, CRM databases, backups, embeddings, logs, and credentials on a private machine.

The base importer runs locally. Optional Voyage embedding calls send the text selected by the embedding script to Voyage AI. Optional enrichment providers may receive company names, positions, or related CRM fields. Configure only providers you trust, and use the opt-out flags or skip those stages when local-only processing is required.

Before sharing diagnostics, remove names, profile URLs, email addresses, message content, notes, database files, and provider responses.
