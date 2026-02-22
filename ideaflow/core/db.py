from __future__ import annotations

import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path.home() / ".local" / "share" / "ideaflow" / "ideas.db"


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    path = db_path or str(DEFAULT_DB_PATH)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.enable_load_extension(True)
    # Lazy import to avoid loading heavy dependencies for --help
    import sqlite_vec
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS ideas (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            body TEXT NOT NULL DEFAULT '',
            status TEXT,
            tags TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS links (
            source_id TEXT NOT NULL REFERENCES ideas(id) ON DELETE CASCADE,
            target_id TEXT NOT NULL REFERENCES ideas(id) ON DELETE CASCADE,
            PRIMARY KEY (source_id, target_id)
        );

        CREATE TABLE IF NOT EXISTS similar (
            idea_id TEXT NOT NULL REFERENCES ideas(id) ON DELETE CASCADE,
            similar_id TEXT NOT NULL REFERENCES ideas(id) ON DELETE CASCADE,
            score REAL NOT NULL,
            PRIMARY KEY (idea_id, similar_id)
        );
    """)
    # vec0 virtual table — CREATE VIRTUAL TABLE doesn't support IF NOT EXISTS,
    # so we check first
    existing = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='vec_ideas'"
    ).fetchone()
    if not existing:
        conn.execute(
            "CREATE VIRTUAL TABLE vec_ideas USING vec0(id TEXT PRIMARY KEY, embedding float[384])"
        )
    conn.commit()
