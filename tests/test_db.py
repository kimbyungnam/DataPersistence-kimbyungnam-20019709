import sqlite3

from storage.db import connect_db


def test_connect_db_sets_row_factory_and_pragmas(tmp_path):
    conn = connect_db(tmp_path / "test.db")
    try:
        assert conn.row_factory is sqlite3.Row

        journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        assert journal_mode.lower() == "wal"

        busy_timeout = conn.execute("PRAGMA busy_timeout").fetchone()[0]
        assert busy_timeout == 5000
    finally:
        conn.close()


def test_connect_db_creates_tables(tmp_path):
    conn = connect_db(tmp_path / "test.db")
    try:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        assert {"samples", "orders"}.issubset(tables)
    finally:
        conn.close()


def test_connect_db_is_idempotent(tmp_path):
    db_path = tmp_path / "test.db"
    conn1 = connect_db(db_path)
    conn1.close()

    # 두 번째 연결도 CREATE TABLE IF NOT EXISTS 덕분에 에러 없이 성공해야 한다.
    conn2 = connect_db(db_path)
    conn2.close()
