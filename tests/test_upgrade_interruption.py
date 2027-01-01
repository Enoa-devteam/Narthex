"""Interrupt the real v2 -> v3 migration inside its transaction, not after rollback."""

import sqlite3
import subprocess
import sys
from contextlib import closing

from zim_pro.db import Database

STOP_BEFORE_VERSION_WRITE = """
import os
import sys
from zim_pro.db import Database

def stop(sql):
    if sql.strip().upper() == "PRAGMA USER_VERSION = 3":
        os._exit(77)

class Interrupted(Database):
    def _migrate(self):
        self._conn.set_trace_callback(stop)
        super()._migrate()

Interrupted(sys.argv[1])
"""


def test_crash_before_version_write_preserves_v2_and_can_retry(tmp_path):
    path = tmp_path / "db.sqlite3"
    db = Database(path)
    db.execute("DROP TABLE answer_evidence")
    db.execute("PRAGMA user_version=2")
    db.execute("INSERT INTO chats(id,title) VALUES ('previous','before upgrade')")
    db.close()
    proc = subprocess.run(
        [sys.executable, "-c", STOP_BEFORE_VERSION_WRITE, str(path)], timeout=30, check=False
    )
    assert proc.returncode == 77
    with closing(sqlite3.connect(path)) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 2
        assert not conn.execute("PRAGMA table_info(answer_evidence)").fetchall()
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    with closing(Database(path)) as db:
        assert db.scalar("PRAGMA user_version") == 3
        assert db.scalar("SELECT title FROM chats WHERE id='previous'") == "before upgrade"
        assert db.scalar("SELECT COUNT(*) FROM answer_evidence") == 0
        assert db.scalar("PRAGMA integrity_check") == "ok"
