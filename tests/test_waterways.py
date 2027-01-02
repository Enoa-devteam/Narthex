import pytest

from zim_pro.clues import consistent
from zim_pro.entities import STOP


@pytest.mark.parametrize(
    ("question", "yes", "no"),
    [
        (
            "记得是连接Alpha和Beta的海峡。",
            "X is a strait. It links Beta and Alpha.",
            "X is a strait. It separates Alpha and Beta.",
        ),
        (
            "记得是分隔Alpha、Beta和Delta的水域。",
            "X is a body of water separating Alpha, Beta, and Delta.",
            "X is a body of water separating Alpha and Beta near Delta.",
        ),
        (
            "記得是由長江及其支流排水的流域。",
            "X Basin is the land drained by the Yangtze River and its tributaries.",
            "X Basin is a tributary of the Yangtze River.",
        ),
        (
            "记得是日本和中国之间的海峡。",
            "X is a strait between Japan and China.",
            "X is a peninsula near a strait between Japan and China.",
        ),
        (
            "记得是位于日本和中国之间的海湾。",
            "X is a gulf between China and Japan.",
            "X is a gulf near Y, which lies between China and Japan.",
        ),
    ],
)
def test_bilingual_relations(question, yes, no):
    assert consistent(question, yes, STOP)
    assert not consistent(question, no, STOP)
    assert not consistent(question, yes.replace(" is ", " is not "), STOP)


def test_never_drop_untranslated_places():
    assert not consistent(
        "记得是连接Alpha和Beta及青峰的海峡。", "X is a strait connecting Alpha and Beta.", STOP
    )


@pytest.mark.parametrize(
    "intro",
    [
        "Sample is a strait where a canal connects Alpha and Beta.",
        "Sample is a strait. A second waterway links Alpha and Beta.",
        "Sample is a strait with a canal that connects Alpha and Beta.",
        "Sample is a strait. It passes another strait. It connects Alpha and Beta.",
    ],
)
def test_foreign_predicate_inside_same_introduction(intro):
    assert not consistent("记得是连接Alpha和Beta的海峡。", intro, STOP)


def test_english_endpoint_groups():
    q = "I recall an international strait separating Alpha from Beta and Gamma."
    assert consistent(
        q, "Example is an international strait. It separates Alpha from Beta and Gamma.", STOP
    )
    for text in [
        "It connects Alpha to Beta and Gamma.",
        "It separates Alpha and Beta from Gamma.",
        "It separates Alpha from Beta. It is near Gamma.",
        "Another strait separates Alpha from Beta and Gamma.",
    ]:
        assert not consistent(q, "Example is an international strait. " + text, STOP)
    q = "I recall a mountain pass connecting East Valley with Lake Delta."
    assert consistent(
        q, "Example is a mountain pass. It connects East Valley with Lake Delta.", STOP
    )
    assert not consistent(
        q, "Example is a mountain pass near a pass connecting East Valley with Lake Delta.", STOP
    )


def test_feature_class_does_not_request_an_extra_measurement():
    from zim_pro.intent import requested_fields

    clue = "I recall a mountainous area in a national park. "
    assert requested_fields(clue + "Give its elevation.") == ["elevation"]
    assert set(requested_fields(clue + "Give its elevation and area.")) == {"area", "elevation"}
    assert requested_fields("Give the urban area in this district.") == ["area"]
