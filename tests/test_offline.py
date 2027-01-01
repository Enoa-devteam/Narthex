import json
import shutil
from pathlib import Path

import httpx
import pytest

from zim_pro import local_model, mcp_server, providers
from zim_pro.config import Config
from zim_pro.db import Database


@pytest.fixture(autouse=True)
def defaults(_isolate_env, monkeypatch):
    monkeypatch.delenv("KIWIX_OFFLINE", raising=False)
    # Proxy settings must not intercept the local model.
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.invalid:3128")
    monkeypatch.setenv("NO_PROXY", "")


@pytest.fixture
def traffic(monkeypatch):
    calls = []
    replies = []

    async def capture(self, request):
        calls.append(request)
        assert request.url.host == "127.0.0.1"
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", capture)
    return calls, replies


def inventory(alias="local", key="gemma"):
    instance = {"id": alias, "config": {"context_length": 8192}}
    model = {"key": key, "type": "llm", "loaded_instances": [instance] if alias else []}
    return httpx.Response(200, json={"models": [model]})


@pytest.mark.parametrize("existing", [False, True])
def test_default_policy(make_client, tmp_path, traffic, existing):
    cfg = Config(state_dir=tmp_path / "state")
    assert cfg.offline and cfg.host == "127.0.0.1"
    if existing:
        db = Database(cfg.db_path)
        providers.save_provider(
            db,
            providers.Provider("remote", "Hosted", "openai", "https://remote.invalid/v1", "secret"),
        )
        db.set_settings(
            dict(
                ai_provider="remote",
                ai_model="cloud",
                mcp_allow_writes=True,
                tts_mode="provider",
                web_mode="api",
                feed_auto_sync=True,
            )
        )
        db.close()
    client = make_client(redis_url="redis://external.invalid")
    ctx = client.app.state.ctx
    assert ctx.db.scalar("SELECT count(*) FROM ai_providers") == int(existing)
    assert providers.get_provider(ctx.db, "remote") is None
    assert [p["id"] for p in client.get("/api/ai/providers").json()] == ["narthex-local"]
    settings = client.get("/api/settings").json()
    assert settings["ai_model"] == ""
    assert settings["web_mode"] == settings["tts_mode"] == "off"
    assert not settings["feed_auto_sync"] and not settings["mcp_allow_writes"]
    mcp = mcp_server.build_mcp(ctx)
    names = {t.name for t in mcp._tool_manager.list_tools()}
    assert "search" in names and "start_update" not in names
    assert client.get("/api/ai/local").json()["state"] == "unconfigured"
    for method, path in [
        ("POST", "catalog/refresh"),
        ("POST", "downloads"),
        ("POST", "ai/providers/test"),
        ("POST", "ai/providers"),
        ("POST", "ai/speech"),
        ("PUT", "settings"),
        ("POST", "updates/start-all"),
        ("GET", "about/latest"),
        ("GET", "network"),
        ("POST", "feeds"),
        ("POST", "build/links"),
        ("GET", "monitor"),
    ]:
        assert client.request(method, "/api/" + path, json={}).status_code == 403
    for change in ({"web": "on"}, {"model": "cloud"}, {"provider": "remote"}):
        assert client.post("/api/ai/ask", json={"question": "test", **change}).status_code == 403
    assert traffic[0] == []
    if existing:
        original = Database(cfg.db_path)
        assert original.get_setting("ai_provider") == "remote"
        assert original.get_setting("mcp_allow_writes")
        assert providers.get_provider(original, "remote").api_key == "secret"


def test_expired_alias_and_recovery_without_restart(make_client, traffic):
    calls, replies = traffic
    client = make_client(local_model="local", local_port=13001, local_key="gemma")
    ctx = client.app.state.ctx
    shutil.copy(Path(__file__).parent / "fixtures/sample.zim", ctx.config.data_dir / "sample.zim")
    ctx.scanner.scan()
    for response, state in [
        (httpx.ConnectError("down"), "unreachable"),
        (httpx.ReadTimeout("slow"), "timeout"),
        (httpx.Response(302, headers={"Location": "https://remote.invalid"}), "port_conflict"),
        (httpx.Response(200, text="wrong service"), "port_conflict"),
        (httpx.Response(507), "resource_exhausted"),
        (httpx.Response(500, text="missing tokenizer"), "vocabulary_missing"),
        (inventory("local", "other"), "alias_conflict"),
        (inventory("", "other"), "model_missing"),
        (inventory(""), "alias_missing"),
    ]:
        replies.append(response)
        result = client.post("/api/ai/ask", json={"question": "water"})
        assert result.status_code == 503 and state in result.text
    assert client.get("/api/search?q=hydration").json()["total"] == 1
    page = client.get("/content/sample/A/water")
    assert "hydration" in page.text
    assert "script-src 'none'" in page.headers["content-security-policy"]
    replies.extend([inventory(), inventory()])
    assert client.get("/api/ai/models").json()[0]["models"] == ["local"]
    assert client.get("/api/ai/local").json()["context"] == 8192
    assert all(str(c.url) == "http://127.0.0.1:13001/api/v1/models" for c in calls)


async def test_local_generation_transport(make_client, traffic):
    calls, replies = traffic
    client = make_client(local_model="local", local_reasoning="none")
    provider = providers.get_provider(client.app.state.ctx.db, "narthex-local")
    replies.append(httpx.Response(500, text="CUDA out of memory"))
    with pytest.raises(providers.AIError, match="resource_exhausted"):
        await providers.complete(provider, "local", [])
    replies.append(httpx.Response(307, headers={"location": "https://remote.invalid"}))
    with pytest.raises(providers.AIError):
        await providers.complete(provider, "local", [])
    replies.append(
        httpx.Response(
            200, text='data: {"choices":[{"delta":{"content":"OK"}}]}\n\ndata: [DONE]\n\n'
        )
    )
    assert await providers.complete(provider, "local", []) == "OK"
    assert len(calls) == 3
    assert all(str(c.url) == "http://127.0.0.1:1234/v1/chat/completions" for c in calls)
    assert json.loads(calls[-1].content)["reasoning_effort"] == "none"


async def test_prepare_loads_only_an_installed_model(traffic, monkeypatch):
    _, replies = traffic
    invoked = []
    monkeypatch.setattr(local_model.subprocess, "run", lambda argv, **kw: invoked.append(argv))
    cfg = Config(local_key="gemma", local_model="local")
    replies.extend([inventory("", "other"), inventory(""), inventory(), inventory()])
    assert (await local_model.prepare(cfg, "0.4", 300)).state == "model_missing"
    assert invoked == []
    assert (await local_model.prepare(cfg, "0.4", 300)).state == "ready"
    assert (await local_model.prepare(cfg, "0.4", 300)).state == "ready"
    assert len(invoked) == 1
    assert invoked[0][:5] == ["lms", "load", "gemma", "--identifier", "local"]
