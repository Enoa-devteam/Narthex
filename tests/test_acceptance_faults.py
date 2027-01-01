"""Offline failure paths using real archive I/O and no live provider."""

import shutil
from pathlib import Path

from zim_pro import local_model


def test_empty_damaged_and_replaced_collection(make_client):
    client = make_client(offline=True)
    ctx = client.app.state.ctx
    assert client.get("/api/search?q=water").json()["books"] == []
    archive = ctx.config.data_dir / "sample.zim"
    archive.write_bytes(b"deliberately incomplete archive")
    ctx.scanner.scan()
    assert ctx.db.scalar("SELECT error FROM books WHERE id='sample'")
    assert client.get("/content/sample/A/water").status_code != 200
    shutil.copyfile(Path(__file__).parent / "fixtures/sample.zim", archive)
    ctx.scanner.scan()
    assert not ctx.db.scalar("SELECT error FROM books WHERE id='sample'")
    assert client.get("/content/sample/A/water").status_code == 200


def test_model_failure_leaves_reading_and_retry_available(make_client, monkeypatch):
    client = make_client(offline=True, local_model="local")
    ctx = client.app.state.ctx
    archive = ctx.config.data_dir / "sample.zim"
    shutil.copyfile(Path(__file__).parent / "fixtures/sample.zim", archive)
    ctx.scanner.scan()

    async def failed(_):
        return local_model.Status("timeout", "timeout")

    async def recovered(_):
        return local_model.Status("ready", "ok")

    monkeypatch.setattr(local_model, "probe", failed)
    response = client.post("/api/ai/ask", json={"question": "What is water?"})
    assert response.status_code == 503 and "timeout" in response.text
    assert client.get("/api/search?q=water").json()["books"]
    assert client.get("/content/sample/A/water").status_code == 200
    assert not ctx.db.scalar("SELECT COUNT(*) FROM chat_messages")
    monkeypatch.setattr(local_model, "probe", recovered)
    assert client.get("/api/ai/local").json()["state"] == "ready"
