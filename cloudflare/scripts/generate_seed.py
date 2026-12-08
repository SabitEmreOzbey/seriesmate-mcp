"""Bundle catalogue-only fixture data. Never exports users or collections."""

import argparse
import json
import sqlite3
from pathlib import Path


def generate(source: Path, output: Path):
    with sqlite3.connect(":memory:") as conn:
        conn.row_factory = sqlite3.Row
        conn.executescript(source.read_text())
        titles = []
        for row in conn.execute("SELECT * FROM titles ORDER BY id"):
            value = dict(row)
            value["genres"] = json.loads(value["genres"])
            value["tags"] = json.loads(value["tags"])
            value["summary"] = value["summary"][:400]
            value["source"] = "seed"
            titles.append(value)
    output.write_text(json.dumps(titles, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    root = Path(__file__).resolve().parents[1]
    parser.add_argument("--source", type=Path, default=root.parent / "fixtures/seed.sql")
    args = parser.parse_args()
    generate(args.source, root / "src/catalogue.json")
