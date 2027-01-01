"""Offline HTTP surface. Requests reach only local library and selected AI operations."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

READ = {
    "/api/health",
    "/api/status",
    "/api/settings",
    "/api/events",
    "/api/books",
    "/api/suggest",
    "/api/search",
    "/api/search/history",
    "/api/ai/providers",
    "/api/ai/models",
    "/api/ai/local",
    "/api/ai/chats",
    "/api/downloads",
    "/api/build/jobs",
    "/api/feeds/runs",
    "/api/updates",
    "/api/about",
    "/api/mcp/keys",
}
WRITE = {"/api/search/history", "/api/ai/ask", "/api/library/rescan", "/api/mcp/keys"}


def allowed(path: str, method: str) -> bool:
    path = path.rstrip("/")
    if not path.startswith("/api/"):
        return True
    if method in {"GET", "HEAD"}:
        return path in READ or path.startswith(("/api/books/", "/api/ai/chats/"))
    if method == "POST":
        return path in WRITE
    if method == "DELETE":
        return path in {"/api/search/history", "/api/ai/chats"} or path.startswith(
            ("/api/ai/chats/", "/api/search/history/", "/api/mcp/keys/")
        )
    return method == "PATCH" and path.startswith("/api/ai/chats/")


def apply_policy(app: FastAPI):
    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if not allowed(request.scope["path"], request.method):
            return JSONResponse({"detail": "Disabled in offline mode"}, 403)
        response = await call_next(request)
        # An additional policy intersects the existing reader sandbox. Static articles
        # cannot initiate navigation from scripts or submit forms while offline.
        policy = (
            "default-src 'self'; img-src 'self' data: blob:; "
            "style-src 'self' 'unsafe-inline'; font-src 'self' data:; "
            "media-src 'self' blob:; object-src 'none'; base-uri 'none'; form-action 'self'; "
        )
        if request.scope["path"].startswith("/content/"):
            policy += "sandbox; script-src 'none'; frame-src 'none'; connect-src 'none'"
        else:
            policy += "connect-src 'self'; script-src 'self' 'unsafe-inline'; frame-src 'self'"
        response.headers.append("Content-Security-Policy", policy)
        response.headers["X-DNS-Prefetch-Control"] = "off"
        return response
