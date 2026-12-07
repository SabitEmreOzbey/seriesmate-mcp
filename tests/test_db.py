import sqlite3

import pytest

from seriesmate_mcp.db import Catalog, init_seed
from seriesmate_mcp.errors import DomainError
from seriesmate_mcp.prefs import Preferences
from seriesmate_mcp.schemas import FeedbackInput


def test_seed_count_and_no_overwrite(tmp_path):
    path = tmp_path / "seed.db"
    init_seed(path)
    content = path.read_bytes()
    init_seed(path)
    assert path.read_bytes() == content
    catalog = Catalog(path)
    assert len(catalog.titles()) == 40
    with pytest.raises(DomainError):
        catalog.query("DELETE FROM titles")
    assert len(catalog.titles()) == 40


def test_actual_sql_timeout(service):
    service.catalog.timeout_ms = 1
    with pytest.raises(DomainError) as error:
        service.catalog.query(
            "WITH RECURSIVE cnt(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM cnt WHERE x<100000000) "
            "SELECT sum(x) FROM cnt"
        )
    assert error.value.code == "timeout" and error.value.retryable


async def test_timeout_envelope(service, user, monkeypatch):
    def slow():
        raise DomainError("timeout", "Query timed out", True)

    monkeypatch.setattr(service.catalog, "titles", slow)
    result = await service.invoke("search_titles", {}, user)
    assert not result.ok and result.error_code == "timeout" and result.retryable


def test_feedback_persists_and_never_mutates_catalog(service):
    before = service.catalog.path.read_bytes()
    value = FeedbackInput(title_id="seed:003", verdict="rejected", note="private note")
    first_id, _ = service.prefs.log("u_demo_1", value)
    reopened = Preferences(service.prefs.path)
    assert reopened.log("u_demo_1", value) == (first_id, True)
    assert reopened.excluded("u_demo_1") == {"seed:003"}
    assert reopened.excluded("u_demo_2") == set()
    assert service.catalog.path.read_bytes() == before


def test_invalid_snapshot_schema(tmp_path):
    path = tmp_path / "bad.db"
    with sqlite3.connect(path) as conn:
        conn.executescript(
            "CREATE TABLE metadata(key TEXT,value TEXT); "
            "INSERT INTO metadata VALUES('schema_version','9');"
        )
    with pytest.raises(ValueError, match="schema"):
        Catalog(path)


def test_concurrent_seed_initialization_never_exposes_partial_catalogue(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    path = tmp_path / "concurrent.db"

    def initialize_and_read(_):
        init_seed(path)
        return len(Catalog(path).titles())

    with ThreadPoolExecutor(max_workers=8) as executor:
        assert list(executor.map(initialize_and_read, range(20))) == [40] * 20
