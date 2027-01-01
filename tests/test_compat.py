import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from zim_pro.library import compat, search


@pytest.mark.parametrize("name", ["Search", "SuggestionSearch"])
def test_missing_search_methods_fail_startup(monkeypatch, make_client, name):
    monkeypatch.setattr(compat.libzim, name, SimpleNamespace())
    with pytest.raises(RuntimeError, match=f"{name}.getResults"):
        make_client()


def test_search_failure_is_distinct_from_zero_hits(monkeypatch, make_client):
    client = make_client()
    ctx = client.app.state.ctx
    shutil.copy(Path(__file__).parent / "fixtures/sample.zim", ctx.config.data_dir / "sample.zim")
    ctx.scanner.scan()
    assert client.get("/api/search?q=nonexistentwordxyz").json()["books"] == []

    def unavailable(*args, **kwargs):
        raise AttributeError("getResults")

    monkeypatch.setattr(search, "search_book", unavailable)
    monkeypatch.setattr(search, "suggest", unavailable)
    for path in ("search?q=test", "search?q=test&book=sample", "suggest?q=test&book=sample"):
        assert client.get("/api/" + path).status_code == 503
