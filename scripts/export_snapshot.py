"""Convert an offline JSON export to schema-v1 SQLite. Never connects to production.

Input contains `titles` and optional `collection` arrays using the fixture schema.
Only explicit catalogue fields are retained; user identifiers are irreversibly keyed
with a per-export random salt. Raw exports and the generated DB must stay out of Git.
"""

import argparse
import hashlib
import hmac
import json
import secrets
import sqlite3
import tempfile
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from seriesmate_mcp.db import seed_sql
from seriesmate_mcp.schemas import Status, TitleDetail


class SourceCollection(BaseModel):
    model_config = ConfigDict(extra="ignore")
    user_id: str = Field(min_length=1)
    title_id: str
    status: Status
    rating: float | None = Field(default=None, ge=0, le=10)


def export(source: Path, target: Path):
    if target.exists():
        raise ValueError("Refusing to replace an existing snapshot")
    payload = json.loads(source.read_text(encoding="utf-8"))
    # Explicit allowlist; arbitrary exported fields are never copied.
    title_fields = set(TitleDetail.model_fields)
    titles = [
        TitleDetail.model_validate(
            {**{k: v for k, v in row.items() if k in title_fields}, "source": "snapshot"}
        )
        for row in payload["titles"]
    ]
    if len(titles) > 10000 or len({t.id for t in titles}) != len(titles):
        raise ValueError("Snapshot must contain at most 10,000 unique titles")
    rows = [SourceCollection.model_validate(r) for r in payload.get("collection", [])]
    salt = secrets.token_bytes(32)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".db") as temp:
        with sqlite3.connect(temp.name) as conn:
            conn.executescript(seed_sql())
            conn.execute("DELETE FROM collection")
            conn.execute("DELETE FROM titles")
            for t in titles:
                conn.execute(
                    "INSERT INTO titles VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (
                        t.id,
                        t.name,
                        t.kind,
                        t.year,
                        t.runtime,
                        json.dumps(t.genres),
                        t.summary,
                        json.dumps(t.tags),
                        t.seasons,
                        t.episodes,
                    ),
                )
            for row in rows:
                opaque = "anon_" + hmac.new(salt, row.user_id.encode(), hashlib.sha256).hexdigest()
                conn.execute(
                    "INSERT INTO collection VALUES (?,?,?,?)",
                    (opaque, row.title_id, row.status, row.rating),
                )
        # Hard link only a fully built file; do not overwrite a concurrently created target.
        import os

        os.link(temp.name, target)
    target.chmod(0o600)
    return len(titles), len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Local JSON export, never a database URL")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    titles, rows = export(args.input, args.output)
    print(f"Wrote {titles} titles and {rows} pseudonymized collection entries")
    print("Review free-text fields manually before publishing. This is not a PII detector.")


if __name__ == "__main__":
    main()
