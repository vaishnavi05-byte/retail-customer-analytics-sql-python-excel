"""Launch from this directory with python -m uvicorn studio:app --port 8787."""
from contextlib import asynccontextmanager
from functools import lru_cache
import re
import sqlite3

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from mcp.server.fastmcp import FastMCP

from analysis import ROOT, PROJECTS, analyst, routing, run, scope
from copilot.api import Question, executive_brief, health, analyse
from copilot.mcp_server import READ_ONLY

server = FastMCP("Portfolio analyst", host="127.0.0.1", stateless_http=True, json_response=True,
                 streamable_http_path="/", max_request_body_size=16384)


@server.tool(annotations=READ_ONLY)
def project_scope(project: str) -> dict:
    """Return the dataset, scope, examples and engine for retail, delivery, hospital or pharma."""
    return scope(project)


@server.tool(annotations=READ_ONLY)
def analyse_project(project: str, question: str) -> dict:
    """Use the selected project's aggregate data and return a grounded answer with evidence."""
    return run(project, question)


@asynccontextmanager
async def lifespan(app):
    routing.get_router()
    async with server.session_manager.run():
        yield


app = FastAPI(title="Analytics portfolio", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]", "testserver"])
app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    return JSONResponse({"detail":"Send one question of up to 400 characters."}, status_code=422)


@app.exception_handler(analyst.InvalidSnapshot)
@app.exception_handler(sqlite3.DatabaseError)
async def source_error(request, exc):
    return JSONResponse({"detail":"The retail source failed a consistency check."}, status_code=503)


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/retail/?view=concentration&n=100")


@app.get("/api/projects/{key}")
def describe(key: str):
    if key not in PROJECTS:
        raise HTTPException(404, "Unknown project.")
    return scope(key)


@app.post("/api/projects/{key}")
def research(key: str, payload: Question):
    if key not in PROJECTS:
        raise HTTPException(404, "Unknown project.")
    try:
        return run(key, payload.question)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


app.add_api_route("/api/health", health, methods=["GET"])
app.add_api_route("/api/brief", executive_brief, methods=["GET"], response_class=HTMLResponse)
app.add_api_route("/api/analyse", analyse, methods=["POST"])
app.mount("/mcp", server.streamable_http_app())
app.mount("/studio", StaticFiles(directory=ROOT / "web"))


@lru_cache(maxsize=8)
def template(key, modified):
    # Only the local combined edition gets the project switcher and shared analyst.
    raw = (PROJECTS[key].web / "index.html").read_text(encoding="utf-8-sig")
    head = '<link rel="stylesheet" href="/studio/host.css"><script defer src="/studio/shell.js"></script>'
    raw = re.sub("</head>", head + "</head>", raw, count=1, flags=re.I)
    element = f'<portfolio-navigation data-project="{key}"></portfolio-navigation>'
    return re.sub(r"(<body\b[^>]*>)", lambda match: match[0] + element, raw, count=1, flags=re.I)


def bind(key, project):
    def dashboard():
        page = project.web / "index.html"
        if not page.is_file():
            raise HTTPException(503, "Report files are missing.")
        return HTMLResponse(template(key, page.stat().st_mtime_ns), headers={"Cache-Control":"no-cache"})
    for suffix in ("/", "/index.html"):
        app.add_api_route("/" + key + suffix, dashboard, methods=["GET"], include_in_schema=False)
    app.mount("/" + key, StaticFiles(directory=project.web, check_dir=False), name=key)


for slug, project in PROJECTS.items():
    bind(slug, project)
