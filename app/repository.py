"""Accès à la base SQLite. Tout le SQL du projet est ici."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS links (
    code        TEXT PRIMARY KEY,
    url         TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    expires_at  TEXT,
    clicks      INTEGER NOT NULL DEFAULT 0,
    last_click  TEXT
);
"""


@dataclass
class Link:
    code: str
    url: str
    created_at: datetime
    expires_at: datetime | None
    clicks: int
    last_click: datetime | None

    @property
    def is_expired(self) -> bool:
        return self.expires_at is not None and self.expires_at <= datetime.now(UTC)


def _parse(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _to_link(row: sqlite3.Row) -> Link:
    return Link(
        code=row["code"],
        url=row["url"],
        created_at=datetime.fromisoformat(row["created_at"]),
        expires_at=_parse(row["expires_at"]),
        clicks=row["clicks"],
        last_click=_parse(row["last_click"]),
    )


class LinkRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.db = connection
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def exists(self, code: str) -> bool:
        return self.db.execute("SELECT 1 FROM links WHERE code = ?", (code,)).fetchone() is not None

    def create(self, code: str, url: str, expires_at: datetime | None) -> Link:
        now = datetime.now(UTC)
        with self.db:
            self.db.execute(
                "INSERT INTO links (code, url, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (code, url, now.isoformat(), expires_at.isoformat() if expires_at else None),
            )
        return Link(code, url, now, expires_at, 0, None)

    def get(self, code: str) -> Link | None:
        row = self.db.execute("SELECT * FROM links WHERE code = ?", (code,)).fetchone()
        return _to_link(row) if row else None

    def list_all(self, limit: int, offset: int) -> list[Link]:
        rows = self.db.execute(
            "SELECT * FROM links ORDER BY created_at DESC LIMIT ? OFFSET ?", (limit, offset)
        ).fetchall()
        return [_to_link(row) for row in rows]

    def register_click(self, code: str) -> None:
        with self.db:
            self.db.execute(
                "UPDATE links SET clicks = clicks + 1, last_click = ? WHERE code = ?",
                (datetime.now(UTC).isoformat(), code),
            )

    def delete(self, code: str) -> bool:
        with self.db:
            cursor = self.db.execute("DELETE FROM links WHERE code = ?", (code,))
        return cursor.rowcount > 0
