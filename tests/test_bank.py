import pytest
from benchmarks.bank import PROTOCOL, load, make_conflicts, validate, validate45
from libzim.reader import Archive

from zim_pro.library.reader import read_article


def test_frozen_cases_and_entity_isolation():
    dev, test = load("regression"), load("acceptance")
    validate(dev, test)
    assert sum(x["answerable"] for x in test) == 85
    assert PROTOCOL["trials"] == ["app_cold", "warm", "warm"]
    assert PROTOCOL["new_session_per_trial"]
    assert dev[0]["baseline"]["queries"][0] == "钨 元素符号"
    test[0]["entity"] = "tungsten"
    with pytest.raises(ValueError, match="leakage"):
        validate(dev, test)


def test_public_conflict_pages(tmp_path):
    archive = Archive(str(make_conflicts(tmp_path)))
    for case in load("acceptance"):
        if case["category"] == "conflict":
            assert len(set(case["fields"].values())) == 2
            for _, path in case["sources"]:
                article = read_article(archive, path)
                assert case["fields"][path[-1]] in article.content.decode()


def test_frozen_replay45_and_its_isolated_archive(tmp_path):
    cases = load("acceptance45")
    rows = load("conflicts45")
    validate45(cases, rows)
    archive = Archive(str(make_conflicts(tmp_path, rows)))
    for row in rows:
        assert row["text"] in read_article(archive, row["path"]).content.decode()
    cases[0]["entity"] = load("acceptance")[0]["entity"]
    with pytest.raises(ValueError, match="Overlap"):
        validate45(cases, rows)
    rows[0]["text"] += "!"
    with pytest.raises(ValueError, match="changed"):
        validate45(load("acceptance45"), rows)


def test_third_bank_excludes_both_earlier_sets():
    from benchmarks.bank import replay_conflicts, validate46

    cases = load("acceptance46")
    ledger = replay_conflicts("acceptance46", cases)
    assert len(ledger) == 10
    for bank in ("acceptance", "acceptance45"):
        for key in ("entity", "sources"):
            bad = dict(cases[0], **{key: load(bank)[0][key]})
            with pytest.raises(ValueError, match="Overlap"):
                validate46([bad, *cases[1:]], ledger)
    ledger[0]["text"] += "!"
    with pytest.raises(ValueError, match="changed"):
        validate46(cases, ledger)
