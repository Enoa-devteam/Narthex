import pytest
from benchmarks.bank import load, replay_conflicts, validate47
from benchmarks.rebind import expected_claim


def test_fourth_bank_frozen_against_all_earlier_ones():
    rows = load("acceptance47")
    ledger = replay_conflicts("acceptance47", rows)
    assert len(ledger) == 10
    for suite in ("acceptance", "acceptance45", "acceptance46"):
        for key in ("sources", "entity", "question"):
            bad = dict(rows[0], **{key: load(suite)[0][key]})
            with pytest.raises(ValueError, match="Overlap"):
                validate47([bad, *rows[1:]], ledger)
    ledger[0]["text"] += "!"
    with pytest.raises(ValueError, match="changed"):
        validate47(rows, ledger)


def test_audit_does_not_count_right_number_in_wrong_form_or_scale():
    case = dict(fields=dict(melting_point="5"), unit="°C", condition="anhydrous")
    claim = dict(property="melting_point", value="5", unit="°C", qualifier="anhydrous")
    assert expected_claim(case, "", claim)
    for patch in [dict(unit="K"), dict(qualifier=""), dict(value="5.1")]:
        assert not expected_claim(case, "", dict(claim, **patch))
