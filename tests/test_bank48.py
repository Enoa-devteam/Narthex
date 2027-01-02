import pytest
from benchmarks.bank import load, protocol_for, replay_conflicts, validate48, verify_hash
from benchmarks.rebind import expected_claim
from benchmarks.review import trial_flags


def test_geography_freeze(tmp_path):
    spec = protocol_for("acceptance48")
    rows = load("acceptance48")
    ledger = replay_conflicts("acceptance48", rows)
    assert len(ledger) == 10
    assert spec["archives"]["en"] != protocol_for("regression")["archives"]["en"]
    f = tmp_path / "test.zim"
    f.write_bytes(b"bad")
    with pytest.raises(ValueError, match="digest"):
        verify_hash(f, spec["archives"]["zh"])
    with pytest.raises(ValueError, match="Overlap"):
        validate48([dict(rows[0], entity=load("acceptance47")[0]["entity"]), *rows[1:]], ledger)
    rows[0]["units"]["max_depth"] = "ft"
    with pytest.raises(ValueError, match="changed"):
        validate48(rows, ledger)


def test_units():
    spec = protocol_for("acceptance48")
    c = load("acceptance48")[0]
    claim = dict(property="max_depth", value="1,850", unit="m")
    assert expected_claim(c, "", claim)
    assert not expected_claim(c, "", dict(claim, unit="ft"))
    for answer in ("1,850 m²", "1,850 km", "1,850", "11,850 m"):
        assert "missing_unit" in trial_flags(c, dict(answer=answer), spec["archives"])
    assert "missing_unit" not in trial_flags(c, dict(answer="1,850 m"), spec["archives"])
