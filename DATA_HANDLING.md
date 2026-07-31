# Data handling

The repository is intended to contain code and synthetic fixtures only. Keep real LinkedIn exports, CRM databases, backups, embeddings, logs, and credentials on a private machine.

The base importer runs locally. Optional Voyage embedding calls send the text selected by the embedding script to Voyage AI. Configure only providers you trust, and skip embeddings when local-only processing is required. Additional enrichment providers are intentionally not part of the first public release until their legacy file-writing code has been separated.

Before sharing diagnostics, remove names, profile URLs, email addresses, message content, notes, database files, and provider responses.
