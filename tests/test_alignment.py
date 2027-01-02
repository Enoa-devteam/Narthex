import sqlite3

from zim_pro.alignment import SCHEMA, lookup, translated


def test_only_explicit_translation():
    assert translated("湖区", "<p>湖区（英語：Lake District），地区。</p>") == "Lake District"
    assert translated("湖区", "<p>湖区毗邻 Lake District。</p>") is None
    assert translated("山", "<p>湖（英文：Lake），正文。</p>") is None


def test_scope_ambiguity_and_fallback(tmp_path):
    file = tmp_path / "名录.sqlite"
    focus = [dict(uuid="en1", id="en")]
    assert lookup(file, "查询青山的海拔", focus) == [] and not file.exists()
    db = sqlite3.connect(file)
    db.execute(SCHEMA)
    db.executemany(
        "INSERT INTO hints VALUES(?,?,?,?,?,?)",
        [
            ("en1", "青山", "Green Hill", "zh", "青山", "english_name"),
            ("en1", "东青山", "East Hill", "zh", "东青山", "english_name"),
            ("en1", "东青山", "Mountain", "zh", "东青山", "english_name"),
            ("en1", "lake park", "Park", "en1", "Lake Park", "redirect"),
            ("en2", "青山", "Blue Mountain", "zh", "青山", "english_name"),
        ],
    )
    db.commit()
    db.close()
    assert lookup(file, "青山的海拔", focus)[0]["title"] == "Green Hill"
    assert not lookup(file, "东青山的海拔", focus)
    assert not lookup(file, "青山", [dict(uuid="changed", id="en")])
    assert lookup(file, "Where is Lake Park?", focus)[0]["title"] == "Park"
    assert not lookup(file, "Where is Lake Parking?", focus)
    file.write_bytes(b"damaged" * 50)
    assert lookup(file, "青山", focus) == []
