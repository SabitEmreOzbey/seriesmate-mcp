import importlib.util
import json
from pathlib import Path

import pytest

from seriesmate_mcp.db import Catalog
from seriesmate_mcp.settings import Settings

spec = importlib.util.spec_from_file_location(
    "export_snapshot", Path(__file__).parents[1] / "scripts/export_snapshot.py"
)
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)


def test_offline_snapshot_pseudonymizes_ids_and_allowlists_fields(service, tmp_path):
    title = service.catalog.get("seed:003").model_dump()
    source = tmp_path / "offline.json"
    source.write_text(
        json.dumps(
            {
                "titles": [{**title, "device_id": "never-copy-this-device"}],
                "collection": [
                    {
                        "user_id": "private-user@example.test",
                        "title_id": title["id"],
                        "status": "completed",
                        "rating": 8,
                        "email": "never-copy-this-email",
                    }
                ],
            }
        )
    )
    target = tmp_path / "snapshot.db"
    assert exporter.export(source, target) == (1, 1)
    catalog = Catalog(target, source="snapshot")
    rows = catalog.query("SELECT * FROM collection")
    assert rows[0]["user_id"].startswith("anon_")
    raw = target.read_bytes()
    assert b"private-user" not in raw and b"never-copy" not in raw
    assert catalog.get(title["id"]).source == "snapshot"
    with pytest.raises(ValueError, match="existing"):
        exporter.export(source, target)


def test_catalog_and_preferences_must_be_separate(tmp_path):
    with pytest.raises(ValueError, match="different"):
        Settings(db_path=tmp_path / "same.db", prefs_path=tmp_path / "same.db")
