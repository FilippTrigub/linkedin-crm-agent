# Contributing

Use synthetic data in tests. Do not submit LinkedIn exports, populated databases, backups, embeddings, logs, or credentials.

Run the test suite before opening a change:

```bash
uv sync --extra test
.venv/bin/pytest -q
```
