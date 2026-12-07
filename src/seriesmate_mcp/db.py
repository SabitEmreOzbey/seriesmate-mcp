import json
import os
import sqlite3
import tempfile
import time
from importlib.resources import files
from pathlib import Path

from .errors import DomainError
from .schemas import TitleDetail

SCHEMA_VERSION = "1"


def seed_sql() -> str:
    packaged = files("seriesmate_mcp").joinpath("data/seed.sql")
    if packaged.is_file():
        return packaged.read_text(encoding="utf-8")
    return (Path(__file__).resolve().parents[2] / "fixtures/seed.sql").read_text(encoding="utf-8")


def init_seed(path: Path) -> None:
    """Create once. Never overwrite an existing seed or snapshot."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return
    # Publish only a completely initialized file. Concurrent startup cannot observe
    # an empty catalogue and cannot overwrite another process' finished file.
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".db") as temporary:
        with sqlite3.connect(temporary.name) as conn:
            conn.executescript(seed_sql())
        try:
            os.link(temporary.name, path)
        except FileExistsError:
            pass


class Catalog:
    def __init__(self, path: Path, timeout_ms: int = 2000, source: str = "seed"):
        self.path, self.timeout_ms, self.source = path.resolve(), timeout_ms, source
        version = self.query("SELECT value FROM metadata WHERE key='schema_version'")
        if not version or version[0]["value"] != SCHEMA_VERSION:
            raise ValueError("Unsupported catalogue schema; expected version 1")

    def query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        deadline = time.monotonic() + self.timeout_ms / 1000
        for attempt in range(2):
            conn = None
            try:
                remaining = max(0, deadline - time.monotonic())
                conn = sqlite3.connect(
                    self.path.as_uri() + "?mode=ro", uri=True, timeout=min(remaining, 0.1)
                )
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA query_only=ON")
                conn.set_progress_handler(lambda: int(time.monotonic() >= deadline), 100)
                return conn.execute(sql, params).fetchall()
            except sqlite3.OperationalError as exc:
                text = str(exc).lower()
                if "locked" in text and attempt == 0 and deadline - time.monotonic() > 0.06:
                    time.sleep(0.05)
                    continue
                if "interrupted" in text or "locked" in text:
                    raise DomainError("timeout", "Catalogue query deadline exceeded", True) from exc
                raise DomainError("upstream_error", "Catalogue is unavailable", True) from exc
            except sqlite3.DatabaseError as exc:
                raise DomainError("upstream_error", "Invalid catalogue database") from exc
            finally:
                if conn is not None:
                    conn.close()
        raise DomainError("timeout", "Catalogue query deadline exceeded", True)

    def detail(self, row) -> TitleDetail:
        return TitleDetail(
            id=row["id"],
            name=row["name"],
            kind=row["kind"],
            year=row["year"],
            runtime=row["runtime"],
            genres=json.loads(row["genres"]),
            summary=row["summary"][:400],
            tags=json.loads(row["tags"]),
            seasons=row["seasons"],
            episodes=row["episodes"],
            source=self.source,
        )

    def titles(self) -> list[TitleDetail]:
        # Fixture/snapshot contract is intentionally small; production-scale search needs an index.
        rows = self.query("SELECT * FROM titles ORDER BY id LIMIT 10001")
        if len(rows) > 10000:
            raise DomainError("upstream_error", "Catalogue exceeds the 10,000 title snapshot limit")
        return [self.detail(row) for row in rows]

    def get(self, title_id: str) -> TitleDetail:
        rows = self.query("SELECT * FROM titles WHERE id=?", (title_id,))
        if not rows:
            raise DomainError("not_found", "Title was not found in this catalogue")
        return self.detail(rows[0])

    def collection(self, user_id: str, status: str | None, limit: int):
        return self.query(
            "SELECT t.*, c.status, c.rating FROM collection c JOIN titles t ON t.id=c.title_id "
            "WHERE c.user_id=? AND (? IS NULL OR c.status=?) ORDER BY t.id LIMIT ?",
            (user_id, status, status, limit),
        )
