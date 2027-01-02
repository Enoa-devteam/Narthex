from zim_pro.clues import consistent, cues
from zim_pro.relevance import Relevance


def test_composed_description_requires_all_translated_terms():
    q = "记得是一种水溶性蓝色染料，用于化妆品着色。"
    text = "A water-soluble blue dye for colouring cosmetics."
    assert consistent(q, text, set())
    assert not consistent(q, text.replace("blue", "red"), set())
    assert not consistent(q, text.replace("water-soluble", "water-insoluble"), set())
    assert not consistent(q, text.replace("cosmetics", "glass"), set())
    assert not consistent(q, "Not " + text, set())
    assert Relevance(q).score("Example", text)[0] > 0


def test_compounds_preserve_distinct_roles():
    q = "一种有机化合物，是吡咯的磷类似物"
    assert consistent(q, "The organic phosphorus analogue of pyrrole.", set())
    assert not consistent(q, "The organic pyrrole analogue of phosphorus.", set())
    assert not consistent(q, "The organic carbon analogue of pyrrole.", set())
    assert not consistent(q, "The organic phosphorus analogue of furan.", set())
    assert {"water", "soluble"} <= cues("水溶性")
    assert "soluble" not in cues("不溶于水")
    assert "phosphorus" not in cues("磷酸盐")
    assert consistent("腰果壳里的酚类脂质", "Phenolic lipids from the shells of cashews.", set())


def test_event_scope_uses_proven_sentence():
    from zim_pro.verification import event_year

    assert event_year("designed at North College in 1981", "designed in 1981", "1981")
    assert not event_year("designed in 1981", "designed in 1970, sold in 1981", "1981")
    assert not event_year("designed in 1981", "discovered in 1981", "1981")


def test_parent_class_is_not_its_own_subfamily():
    from zim_pro.entities import identity_evidence

    q = "I recall a sub-family of minerals named after a mountain."
    wrong = "Minerals are a family of substances named after a mountain."
    assert not consistent(q, wrong, set())
    assert consistent(q, "A subfamily of minerals named after a mountain.", set())
    assert not identity_evidence(
        "Formula of White Blue Crystal?",
        dict(
            subject="White Blue Crystal",
            qualifier="lead",
            quote="White Blue Crystal is an inorganic chemical.",
        ),
    )
