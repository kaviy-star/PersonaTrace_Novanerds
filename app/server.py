"""FastAPI app: product UI, JSON API, live event stream and the bundled demo apps."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from demo_apps.router import router as demo_router

from . import db, logging_setup
from .config import APP_PASSWORD, PRODUCT_NAME, ROOT, RUNS_DIR, VERSION
from .security import SECURITY_HEADERS, check_basic_auth

logging_setup.setup()
log = logging_setup.get("server")

# Paths reachable without the app password: demo apps (the persona browsers use them), health, assets.
PUBLIC_PREFIXES = ("/demo", "/healthz", "/static")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    n = db.recover_interrupted()
    if n:
        log.warning("marked %d interrupted run(s) as failed after restart", n)
    log.info("%s %s ready", PRODUCT_NAME, VERSION)
    yield


app = FastAPI(title=PRODUCT_NAME, version=VERSION, lifespan=lifespan, docs_url="/api/docs", redoc_url=None)


@app.middleware("http")
async def guard(request: Request, call_next):
    path = request.url.path
    if APP_PASSWORD and not path.startswith(PUBLIC_PREFIXES):
        if not check_basic_auth(request.headers.get("authorization"), APP_PASSWORD):
            return Response("Sign in required", status_code=401, headers={"WWW-Authenticate": f'Basic realm="{PRODUCT_NAME}"'})
    resp = await call_next(request)
    for k, v in SECURITY_HEADERS.items():
        resp.headers.setdefault(k, v)
    if path.startswith("/static/fonts") or path.startswith("/static/vendor"):
        resp.headers["Cache-Control"] = "public, max-age=604800, immutable"
    return resp


app.mount("/static", StaticFiles(directory=str(ROOT / "app" / "static")), name="static")
app.mount("/media", StaticFiles(directory=str(RUNS_DIR)), name="media")
app.include_router(demo_router, prefix="/demo")

from . import routes  # noqa: E402,F401  (registers UI + API routes)
