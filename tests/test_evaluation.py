from copy import deepcopy
from pathlib import Path

import httpx
import pytest

from zim_pro import evaluate, local_model, providers
from zim_pro.config import Config
from zim_pro.eval_report import compare, fields_missing, percentile, summarize


async def test_ci_smoke_uses_no_model_or_network(monkeypatch):
    attempted = []

    async def deny(*args):
        attempted.append(True)
        raise AssertionError("network")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", deny)
    cfg = Config(offline=True, data_dir=Path(__file__).parent / "fixtures", local_model="mock")
    rows = await evaluate.execute(evaluate.smoke_cases(), {"sample": "sample"}, cfg, "fixed", True)
    assert len(rows) == len({r["chat"] for r in rows}) == 6
    assert not attempted
    assert all(r["first_ms"] is not None and not r["errors"] for r in rows)
    assert rows[0]["answer"] == "Water [1]" and rows[0]["sources"][0]["path"] == "A/water"
    assert all(not r["sources"] for r in rows[3:])
    assert set(rows[0]["stages_ms"]) == {"plan", "search", "extract", "generate", "verify"}
    assert rows[0]["peak_rss"] > 0
    before = dict(conditions={"mode": "fixed"}, summary=summarize(rows))
    assert before["summary"]["factual_pass_rate"] is None
    rows[-1]["errors"] = ["timeout"]
    rows[-1]["failure"] = "timeout"
    after = dict(conditions={"mode": "fixed"}, summary=summarize(rows))
    counts = after["summary"]["categories"]["absent"]
    assert counts["questions"] == 1 and counts["completed_all_trials"] == 0
    assert compare(before, after)["absentwordxyz"]["new_errors"] == ["timeout"]
    wrong = deepcopy(after)
    wrong["conditions"]["mode"] = "real"
    with pytest.raises(ValueError, match="conditions"):
        compare(before, wrong)


def test_percentiles_and_field_boundaries():
    assert percentile([None, 5, 3, 4, 1, 2], 0.95) == 5
    assert percentile([None], 0.50) is None
    assert fields_missing("Wrong 174 [74]", dict(symbol="W", number="74")) == ["symbol", "number"]
    assert not fields_missing("H₂O [1]", dict(formula="H2O"))


async def test_strata_probe_checks_residency_and_never_wakes_lazy_models(monkeypatch):
    cfg = Config(
        offline=True,
        local_engine="strata",
        local_port=8080,
        local_model="alias",
        strata_api_key="local-secret",
    )
    requests = []
    loaded = False

    async def reply(self, request):
        requests.append(request)
        assert request.url.host == "127.0.0.1" and request.url.port == 8080
        if request.url.path == "/health":
            assert "Authorization" not in request.headers
            return httpx.Response(200, json=dict(service="strata", loaded=loaded, model="mock"))
        assert request.headers["Authorization"] == "Bearer local-secret"
        if request.url.path == "/v1/models":
            return httpx.Response(
                200,
                json={
                    "data": [
                        dict(
                            id="alias",
                            alias_of="mock",
                            owned_by="strata",
                            status={"value": "loaded"},
                            context_length=8192,
                        )
                    ]
                },
            )
        assert request.url.path == "/v1/chat/completions"
        return httpx.Response(
            200, text='data: {"choices":[{"delta":{"content":"mock"}}]}\n\ndata: [DONE]\n\n'
        )

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", reply)
    assert (await local_model.prepare(cfg, "0.5", 60)).state == "unloaded"
    assert len(requests) == 1
    loaded = True
    assert (await local_model.probe(cfg)).context == 8192
    provider = providers.Provider("narthex-local", "Strata", "strata", "", "", local=cfg)
    assert await providers.complete(provider, "alias", []) == "mock"
    cfg.local_model = "missing"
    assert (await local_model.probe(cfg)).state == "model_missing"
    assert "local-secret" not in str(cfg)
    assert sum(r.method == "POST" for r in requests) == 1


@pytest.mark.parametrize("passages", [False, True])
async def test_diagnose_citation_outside_prompt_and_opt_in_export(passages):
    record = dict(
        mode="passages" if passages else "metadata",
        searches=[dict(mode="fulltext")],
        candidates=[dict(book="sample", canonical="A/water", read=True)],
        plan={"queries": ["water"]},
        sources=[dict(n=2, book="sample", path="A/index", body="private")],
    )

    def reply(request):
        if request.url.path.endswith("/traces"):
            return httpx.Response(200, json=[record])
        assert request.url.path == "/content/sample/A/water"
        return httpx.Response(200, content=b"Water")

    frames = [
        (0, "chat", {"id": "abc"}),
        (1, "sources", {"sources": [dict(n=1, book="sample", path="A/water")]}),
        (2, "delta", "Water [1]"),
        (3, "done", {}),
    ]
    row = dict(mode="real", first_ms=None, failure=None, answer="", stages_ms={}, errors=[])
    async with httpx.AsyncClient(
        base_url="http://testserver", transport=httpx.MockTransport(reply)
    ) as client:
        await evaluate.inspect_events(
            client, {"fields": {}}, {("sample", "A/water")}, row, frames, True, False, passages
        )
    assert row["errors"] == ["target_not_in_prompt", "citation_not_in_prompt"]
    assert row["plan"] == record["plan"]
    assert ("private" in str(row)) == passages
    assert ("trace" in row) == passages


@pytest.mark.parametrize("searches", [[], [dict(mode="fulltext", hits=0)]])
async def test_negative_case_requires_a_search_even_when_no_fields_expected(searches):
    record = dict(mode="metadata", candidates=[], sources=[], searches=searches)
    frames = [(0, "chat", {"id": "abc"}), (1, "delta", "No evidence."), (2, "done", {})]
    row = dict(
        mode="real", first_ms=None, failure=None, answer="", stages_ms={}, errors=[], sources=[]
    )
    async with httpx.AsyncClient(
        base_url="http://testserver",
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json=[record])),
    ) as client:
        await evaluate.inspect_events(client, {"fields": {}}, set(), row, frames, True, False)
    assert row["errors"] == ([] if searches else ["search_skipped"])
