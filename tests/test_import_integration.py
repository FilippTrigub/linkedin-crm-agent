from pathlib import Path

from _scripts.migrate_crm import import_export


def test_fixture_import_is_idempotent(tmp_path: Path):
    export = Path(__file__).parent / "fixtures"
    db = tmp_path / "crm.db"
    first = import_export(export, db)
    second = import_export(export, db)
    assert first["created"] == 2
    assert first["connections"] == 2
    assert second["skipped"] == 1
