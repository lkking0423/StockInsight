"""Store original and cleaned news together, sharing records across searches."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import asdict
from pathlib import Path

from .cleaner import CleanIntelItem

SCHEMA = """
CREATE TABLE IF NOT EXISTS raw_intel (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    media_name TEXT NOT NULL,
    url TEXT UNIQUE NOT NULL,
    published_at TEXT,
    fetched_at TEXT NOT NULL,
    raw_title TEXT NOT NULL,
    raw_content TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS clean_intel (
    raw_id INTEGER PRIMARY KEY REFERENCES raw_intel(id),
    clean_title TEXT NOT NULL,
    clean_content TEXT NOT NULL,
    content_hash TEXT UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS intel_queries (
    keyword TEXT NOT NULL,
    raw_id INTEGER NOT NULL REFERENCES clean_intel(raw_id),
    PRIMARY KEY (keyword, raw_id)
);
"""

SELECT_NEWS = """
SELECT raw_intel.*, clean_intel.clean_title, clean_intel.clean_content
FROM raw_intel JOIN clean_intel ON raw_intel.id = clean_intel.raw_id
"""
NEWEST_FIRST = "ORDER BY published_at DESC, fetched_at DESC, id DESC"


class IntelStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            connection.executescript(SCHEMA)
        except sqlite3.Error:
            connection.close()
            raise
        return connection

    def save_results(
        self, keyword: str, items: list[CleanIntelItem], fetched_at: str
    ) -> tuple[list[dict], int]:
        if not items:
            return [], 0

        ids: set[int] = set()
        inserted_count = 0
        with closing(self._connect()) as connection, connection:
            # Reserve the write lock before checking the two unique keys.
            connection.execute("BEGIN IMMEDIATE")
            for item in items:
                existing = connection.execute(
                    """
                    SELECT id FROM raw_intel WHERE url = :url
                    UNION ALL
                    SELECT raw_id FROM clean_intel WHERE content_hash = :content_hash
                    LIMIT 1
                    """,
                    {"url": item.url, "content_hash": item.content_hash},
                ).fetchone()
                if existing is None:
                    values = asdict(item) | {"fetched_at": fetched_at}
                    cursor = connection.execute(
                        """
                        INSERT INTO raw_intel (
                            source, source_id, media_name, url, published_at,
                            fetched_at, raw_title, raw_content
                        ) VALUES (
                            :source, :source_id, :media_name, :url, :published_at,
                            :fetched_at, :raw_title, :raw_content
                        )
                        """,
                        values,
                    )
                    raw_id = cursor.lastrowid
                    connection.execute(
                        """
                        INSERT INTO clean_intel (raw_id, clean_title, clean_content, content_hash)
                        VALUES (:raw_id, :clean_title, :clean_content, :content_hash)
                        """,
                        values | {"raw_id": raw_id},
                    )
                    inserted_count += 1
                else:
                    raw_id = existing["id"]

                ids.add(raw_id)
                connection.execute(
                    """
                    INSERT INTO intel_queries (keyword, raw_id) VALUES (?, ?)
                    ON CONFLICT (keyword, raw_id) DO NOTHING
                    """,
                    (keyword, raw_id),
                )

            placeholders = ", ".join("?" for _ in ids)
            rows = connection.execute(
                f"{SELECT_NEWS} WHERE id IN ({placeholders}) {NEWEST_FIRST}", tuple(ids)
            ).fetchall()
        return [dict(row) for row in rows], inserted_count

    def cached_results(self, keyword: str, limit: int) -> list[dict]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                f"""
                {SELECT_NEWS}
                JOIN intel_queries ON raw_intel.id = intel_queries.raw_id
                WHERE intel_queries.keyword = ?
                {NEWEST_FIRST} LIMIT ?
                """,
                (keyword, limit),
            ).fetchall()
        return [dict(row) for row in rows]
