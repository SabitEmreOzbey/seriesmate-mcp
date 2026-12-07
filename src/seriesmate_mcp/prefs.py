import hashlib
import sqlite3
import time
import uuid
from pathlib import Path

from .errors import DomainError
from .schemas import FeedbackInput, FeedbackRecord


class Preferences:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS feedback (user_id TEXT NOT NULL, "
                "title_id TEXT NOT NULL, feedback_id TEXT NOT NULL, fingerprint TEXT NOT NULL, "
                "verdict TEXT NOT NULL, mood TEXT, note TEXT, updated_ns INTEGER NOT NULL, "
                "PRIMARY KEY(user_id, title_id))"
            )
        path.chmod(0o600)

    def connect(self):
        return sqlite3.connect(self.path, timeout=2)

    def log(self, user_id: str, value: FeedbackInput) -> tuple[str, bool]:
        fingerprint = hashlib.sha256(value.model_dump_json().encode()).hexdigest()
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute(
                    "SELECT feedback_id, fingerprint FROM feedback WHERE user_id=? AND title_id=?",
                    (user_id, value.title_id),
                ).fetchone()
                if row and row[1] == fingerprint:
                    return row[0], True
                feedback_id = str(uuid.uuid4())
                conn.execute(
                    "INSERT INTO feedback VALUES (?,?,?,?,?,?,?,?) "
                    "ON CONFLICT(user_id,title_id) DO UPDATE SET "
                    "feedback_id=excluded.feedback_id, fingerprint=excluded.fingerprint, "
                    "verdict=excluded.verdict,mood=excluded.mood,note=excluded.note, "
                    "updated_ns=excluded.updated_ns",
                    (
                        user_id,
                        value.title_id,
                        feedback_id,
                        fingerprint,
                        value.verdict,
                        value.mood,
                        value.note,
                        time.time_ns(),
                    ),
                )
                return feedback_id, False
        except sqlite3.OperationalError as exc:
            raise DomainError("timeout", "Preference store is busy", True) from exc

    def recent(self, user_id: str) -> list[FeedbackRecord]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT title_id, verdict, mood FROM feedback WHERE user_id=? "
                "ORDER BY updated_ns DESC LIMIT 25",
                (user_id,),
            ).fetchall()
        return [FeedbackRecord(title_id=r[0], verdict=r[1], mood=r[2]) for r in rows]

    def excluded(self, user_id: str) -> set[str]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT title_id FROM feedback WHERE user_id=? AND verdict='rejected'", (user_id,)
            ).fetchall()
        return {r[0] for r in rows}
