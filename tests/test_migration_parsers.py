from pathlib import Path

from _scripts.migrate_crm import connection_rows, normalize


def test_connections_parser_skips_linkedin_preamble(tmp_path: Path):
    path = tmp_path / "Connections.csv"
    path.write_text('Notes:\n"export note"\n\nFirst Name,Last Name,URL\nA,B,https://linkedin.com/in/a\n', encoding="utf-8")
    assert connection_rows(path)[0]["URL"].endswith("/a")


def test_normalize_is_case_and_whitespace_insensitive():
    assert normalize("  Ada   Lovelace ") == "ada lovelace"
