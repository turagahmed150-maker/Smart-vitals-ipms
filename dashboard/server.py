"""Smart Vitals dashboard service (R5, R8, R10).

A small web server that serves the dashboard page and passes the browser's requests on to the API.
It has no database and no access to patient data of its own: everything comes from the API over
HTTP, with the logged-in user's token, so the API's access rules (R5) always apply.

The token is kept in an HttpOnly, SameSite=Strict cookie: page scripts cannot read it, and other
websites cannot make the browser send it.
"""
import os
from pathlib import Path

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

STATIC = Path(__file__).resolve().parent / "static"
COOKIE = "sv_token"
ALLOWED = ("me", "patients", "alerts")          # the only API paths the browser may reach through here
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",                # patient data must not stay in the browser cache
}


def create_dashboard(api_url: str | None = None, client: httpx.Client | None = None) -> FastAPI:
    api = client or httpx.Client(base_url=api_url or os.environ.get("SMARTVITALS_API", "http://127.0.0.1:8000"),
                                 timeout=10.0)
    app = FastAPI(title="Smart Vitals dashboard", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    def api_down() -> JSONResponse:
        return JSONResponse({"detail": "The Smart Vitals API is not reachable. Is `python -m app` running?"}, 503)

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.post("/login")
    async def login(request: Request):
        try:
            r = api.post("/auth/login", json=await request.json())
        except httpx.TransportError:
            return api_down()
        if r.status_code != 200:
            return JSONResponse(r.json(), r.status_code)
        body = r.json()
        response = JSONResponse({"role": body["role"], "username": body["username"]})
        response.set_cookie(COOKIE, body["token"], httponly=True, samesite="strict", max_age=8 * 3600)
        return response

    @app.post("/logout")
    def logout(request: Request):
        token = request.cookies.get(COOKIE)
        if token:
            try:
                api.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
            except httpx.TransportError:
                pass
        response = JSONResponse({"ok": True})
        response.delete_cookie(COOKIE)
        return response

    @app.api_route("/api/{path:path}", methods=["GET", "PUT", "POST"])
    async def forward(path: str, request: Request):
        if not path.split("/")[0] in ALLOWED or ".." in path:
            return JSONResponse({"detail": "not found"}, 404)
        token = request.cookies.get(COOKIE, "")
        if not token:
            return JSONResponse({"detail": "please log in"}, 401)
        try:
            r = api.request(request.method, "/" + path, params=dict(request.query_params),
                            content=await request.body(),
                            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        except httpx.TransportError:
            return api_down()
        return Response(r.content, r.status_code, media_type="application/json")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
