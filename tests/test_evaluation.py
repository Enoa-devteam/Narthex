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
