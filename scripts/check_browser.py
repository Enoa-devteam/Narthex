"""Opt-in browser rehearsal. Run from a checkout, never against a user's running app."""

import argparse
import json
import os
import shutil
import subprocess
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
# The child owns its loopback socket, publishes the actual port and dies on stdin EOF.
# This also works when the virtualenv launcher is a separate Windows process.
CHILD = """
import os, socket, sys, threading
from pathlib import Path

def stop():
    sys.stdin.buffer.read()
    os._exit(0)

def loopback(event, args):
    if event in ("socket.connect", "socket.getaddrinfo"):
        peer = args[1] if event == "socket.connect" else args[:2]
        if isinstance(peer, tuple) and peer[0] not in ("127.0.0.1", "::1"):
            print("Blocked external connection", file=sys.stderr, flush=True)
            Path("external").touch()
            raise PermissionError("loopback only")

threading.Thread(target=stop, daemon=True).start()
sys.addaudithook(loopback)
import uvicorn
from zim_pro.config import Config
from zim_pro.main import create_app
cfg = Config(_env_file=None, data_dir=Path("books").resolve(), state_dir=Path.cwd(),
             offline=True, admin_token=None, redis_url=None)
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    Path("port").write_text(str(sock.getsockname()[1]))
    options = uvicorn.Config(create_app(cfg), log_config=None, access_log=False)
    uvicorn.Server(options).run(sockets=[sock])
"""


@contextmanager
def server(python, state, offline=False):
    env = dict(os.environ, KIWIX_WEB_DIR=str(ROOT / "web/dist"), PYTHONUTF8="1")
    if offline:
        env["KIWIX_LOCAL_PORT"] = "1"
    port = state / "port"
    port.unlink(missing_ok=True)
    child = subprocess.Popen([python, "-c", CHILD], cwd=state, env=env, stdin=subprocess.PIPE)
    try:
        client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(150):
            if child.poll() is not None:
                raise RuntimeError("Isolated server failed to start")
            if port.exists() and port.read_text().isdigit():
                url = "http://127.0.0.1:" + port.read_text()
                try:
                    with client.open(url + "/api/status", timeout=2) as resp:
                        if json.load(resp)["offline"]:
                            break
                except OSError:
                    pass
            time.sleep(0.2)
        else:
            raise TimeoutError("Waiting for local application")
        yield url
    finally:
        child.stdin.close()
        child.wait(timeout=15)
        assert not (state / "external").exists(), "Application attempted external access"


def send(page, url, case, cancel=False):
    page.goto(url + "/ask")
    page.get_by_role("heading", name="馆藏问答").wait_for()
    if len(case["scope"]) == 1:
        page.get_by_role("button", name="全部馆藏").first.click()
        title = "化学维基百科" if case["scope"] == ["zh"] else "Chemistry by Wikipedia"
        page.get_by_role("option", name=title).first.click()
    box = page.get_by_role("textbox", name="问题")
    box.fill(case["question"])
    button = page.get_by_role("button", name="发送", exact=True)
    expect(button).to_be_enabled(timeout=15000)
    if cancel:
        button.click()
        page.wait_for_url("**/ask/*")
        page.get_by_role("button", name="取消", exact=True).click()
        page.get_by_text("已取消本次问答").first.wait_for()
        return page.url.removeprefix(url)
    with page.expect_response("**/api/ai/ask", timeout=30000) as reply:
        button.click()
    stream = reply.value.body().decode()
    assert "event: done" in stream and "event: error" not in stream
    assert stream.index("event: verification") < stream.index("event: delta")
    answer = page.locator(".answer").last
    answer.wait_for()
    expect(button).to_be_visible()
    links = answer.locator("a.cite")
    refs = [
        {"href": link.get_attribute("href"), "title": link.get_attribute("title")}
        for link in links.all()
    ]
    print(case["id"], "links", len(refs), flush=True)
    if case["id"] in ("miss", "outside"):
        assert not refs and "不足" in answer.inner_text()
    else:
        assert refs
    return dict(
        id=case["id"], path=page.url.removeprefix(url), answer=answer.inner_text(), refs=refs
    )


def reopen(page, url, result, output):
    for i, ref in enumerate(result["refs"]):
        page.goto(url + result["path"])
        link = page.locator(".answer a.cite").nth(i)
        href = link.get_attribute("href")
        assert href == ref["href"] and "nx_source=" in href
        link.click()
        page.wait_for_url("**/read/**")
        frame = page.frame_locator("iframe").first
        node = frame.locator("#narthex-passage" if "nx_fragment=" in href else "body")
        expect(node).to_be_visible()
        ref["text"] = node.inner_text()[:600]
        print("reopened", result["id"], i, ref["title"], flush=True)
        if result["id"] == "gold" and i == 1:
            page.screenshot(path=output / "position.png")
    if result["id"] == "gold":
        texts = [ref["text"] for ref in result["refs"]]
        assert "79" in result["answer"] and "Au" in result["answer"]
        assert len(texts) == 4
        for offset, line in enumerate(result["answer"].split("原文与字段释义")[0].split("。")[:2]):
            key = "Au" if "符号" in line else "79"
            assert all(key in text for text in texts[2 * offset : 2 * offset + 2])


def exercise(python, data, output):
    cases = [
        json.loads(x)
        for x in (ROOT / "benchmarks/regression.jsonl").read_text(encoding="utf8").splitlines()
    ]
    cases.insert(
        0,
        dict(
            id="gold",
            question="金元素的化学符号和原子序数是什么？请用中文回答。",
            scope=["zh", "en"],
        ),
    )
    output.mkdir(parents=True)
    reports, denied, errors = [], [], []
    with TemporaryDirectory() as folder, sync_playwright() as pw:
        state = Path(folder)
        (state / "books").mkdir()
        specs = json.loads((ROOT / "benchmarks/protocol.json").read_text(encoding="utf8"))[
            "archives"
        ]
        for lang in ("zh", "en"):
            shutil.copyfile(data / specs[lang]["file"], state / "books" / specs[lang]["file"])
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1400, "height": 900})
        page.set_default_timeout(15000)
        allowed = set()

        def route(req):
            if any(req.request.url.startswith(base + "/") for base in allowed):
                req.continue_()
            else:
                denied.append(req.request.url)
                req.abort()

        page.route("**/*", route)
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        with server(python, state) as url:
            allowed.add(url)
            page.goto(url + "/settings")
            page.get_by_text("默认展开原文和字段释义").click()
            for case in cases:
                reports.append(send(page, url, case))
                if case["id"] in ("gold", "outside", "pair"):
                    page.screenshot(path=output / (case["id"] + ".png"))
            cancelled = send(page, url, cases[0], cancel=True)
            page.wait_for_timeout(500)
            page.goto("about:blank")
        with server(python, state, offline=True) as url:
            allowed.add(url)
            page.goto(url + "/ask")
            page.get_by_text("本机模型暂不可用，仍可查阅资料。").first.wait_for()
            page.screenshot(path=output / "offline.png")
            page.get_by_role("link", name="检索原文").first.click()
            page.wait_for_url("**/search")
            history = page.request.get(url + "/api/ai/chats/" + cancelled.rsplit("/", 1)[-1]).json()
            assert not any(m["role"] == "assistant" and m["content"] for m in history["messages"])
            for result in reports:
                reopen(page, url, result, output)
            path = (
                reports[0]["refs"][0]["href"]
                .replace("/read/", "/content/")
                .split("&nx_fragment")[0]
            )
            for suffix in ("0", "&nx_fragment=invalid"):
                assert page.request.get(url + path + suffix).status == 410
        browser.close()
    assert not errors and not denied, (errors, denied)
    (output / "ui.json").write_text(
        json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print("OK", len(reports), "cases,", sum(len(r["refs"]) for r in reports), "references")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", type=Path, required=True, help="Installed checkout interpreter")
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New private directory")
    args = parser.parse_args()
    exercise(args.python.resolve(strict=True), args.data, args.output)
