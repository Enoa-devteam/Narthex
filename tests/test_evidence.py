import json
import shutil
import sqlite3
from pathlib import Path

from zim_pro import ai, evidence
from zim_pro.db import Database
from zim_pro.library.scanner import read_book


def test_numbering_does_not_define_fragment_identity():
    s = ai.Source(
        1,
        "library",
        "E",
        "exact excerpt",
        path="A/E",
        edition=dict(uuid="u", language="en", date="2025"),
    )
    assert evidence.snapshot(s) is None
    ai._format_sources([s], 100)
    first = evidence.snapshot(s)
    s.n = 4
    assert evidence.snapshot(s)["fragments"] == first["fragments"]
    s.sent = "other excerpt"
    second = evidence.snapshot(s)
    assert second["source_id"] == first["source_id"]
    assert second["fragments"] != first["fragments"]
    s.edition["date"] = "2026"
    assert evidence.snapshot(s)["source_id"] != first["source_id"]
    assert "sent" not in ai.public_source(s)


def test_history_version_binding_and_cascade(make_client):
    client = make_client()
    ctx = client.app.state.ctx
    path = ctx.config.data_dir / "sample.zim"
    shutil.copy(Path(__file__).parent / "fixtures" / "sample.zim", path)
    ctx.scanner.scan()
    db = ctx.db
    row = read_book(path)
    s = ai.Source(1, "library", "Water", "Original", book="sample", path="A/water")
    s.edition = {k: row[k] for k in ("uuid", "date", "language")}
    s.sent = "Original password=private"
    db.execute("INSERT INTO chats(id,title) VALUES ('c','old')")
    query = "INSERT INTO chat_messages(chat_id,role,sources) VALUES ('c','assistant',?)"
    db.execute(query, (json.dumps([ai.public_source(s)]),))
    cur = db.execute(query, (json.dumps([ai.public_source(s)]),))
    evidence.save(db, cur.lastrowid, [s], None)
    old, new = client.get("/api/ai/chats/c").json()["messages"]
    assert old["evidence_status"] == "unverified" and not old["sources"][0]["path"]
    assert new["sources"][0]["edition_status"] == "original"
    db.execute("UPDATE books SET uuid='replacement'")
    replay = client.get("/api/ai/chats/c").json()["messages"][-1]
    archived = replay["sources"][0]
    assert archived["edition_status"] == "archived" and not archived["book"]
    assert "Original" in archived["excerpt"] and "private" not in str(replay)
    client.delete("/api/ai/chats/c")
    assert not db.scalar("SELECT COUNT(*) FROM answer_evidence")


def test_upgrade_restart_and_restore_copy(tmp_path):
    path = tmp_path / "old.db"
    db = Database(path)
    db.execute("DROP TABLE answer_evidence")
    db.execute("PRAGMA user_version=2")
    db.execute("INSERT INTO chats(id,title) VALUES ('c','old')")
    db.close()
    with sqlite3.connect(path) as src, sqlite3.connect(tmp_path / "copy.db") as dest:
        src.backup(dest)
    copy = Database(tmp_path / "copy.db")
    assert copy.scalar("PRAGMA user_version") == 3
    copy.execute("INSERT INTO chat_messages(chat_id,role) VALUES ('c','assistant')")
    copy.execute("INSERT INTO answer_evidence VALUES (1,'[]')")
    copy.close()
    reopened = Database(tmp_path / "copy.db")
    assert reopened.scalar("SELECT COUNT(*) FROM answer_evidence") == 1
    reopened.close()
    with sqlite3.connect(path) as src, sqlite3.connect(tmp_path / "copy.db") as dest:
        src.backup(dest)
        assert dest.execute("PRAGMA user_version").fetchone()[0] == 2
        assert dest.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
