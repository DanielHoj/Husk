import sqlite3

from ideaflow.core.db import get_connection, init_db


def test_init_db_creates_tables(tmp_path):
    db_path = tmp_path / "test.db"
    conn = get_connection(str(db_path))
    init_db(conn)

    # Check ideas table exists
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()
    table_names = [t[0] for t in tables]
    assert "ideas" in table_names
    assert "links" in table_names

    # Check ideas columns
    cols = conn.execute("PRAGMA table_info(ideas)").fetchall()
    col_names = [c[1] for c in cols]
    assert "id" in col_names
    assert "title" in col_names
    assert "body" in col_names
    assert "status" in col_names
    assert "tags" in col_names
    assert "created_at" in col_names
    assert "updated_at" in col_names

    conn.close()


def test_init_db_creates_vec_table(tmp_path):
    db_path = tmp_path / "test.db"
    conn = get_connection(str(db_path))
    init_db(conn)

    # vec0 virtual tables show up in sqlite_master
    vtables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='vec_ideas'"
    ).fetchall()
    assert len(vtables) == 1

    conn.close()


def test_init_db_idempotent(tmp_path):
    db_path = tmp_path / "test.db"
    conn = get_connection(str(db_path))
    init_db(conn)
    init_db(conn)  # Should not raise
    conn.close()
