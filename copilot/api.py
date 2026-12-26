"""Run locally with python -m uvicorn copilot.api:app --host 127.0.0.1 --port 8765."""
from contextlib import asynccontextmanager
from pathlib import Path
import sqlite3

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import analyst, brief, retail_copilot as sql
from .mcp_server import server, retail_scope
from .routing import get_router

WEB = Path(__file__).resolve().parents[1] / "web"
mcp_app = server.streamable_http_app()


@asynccontextmanager
async def lifespan(app):
    get_router()
    async with server.session_manager.run():
        yield


app = FastAPI(title="Retail Analyst", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]", "testserver"])
app.add_middleware(GZipMiddleware, minimum_size=1000)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=400)


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError):
    return JSONResponse({"detail": "Send one question of up to 400 characters."}, status_code=422)


@app.exception_handler(analyst.InvalidSnapshot)
@app.exception_handler(sqlite3.DatabaseError)
async def unavailable(request: Request, exc: Exception):
    return JSONResponse({"detail": "The reporting snapshot is unavailable or inconsistent."}, status_code=503)


@app.get("/api/health")
def health():
    with sql.reporting_session() as con:
        sql.run_tool(con, "total", {})
    return {"status": "ok", "engine": get_router().name, "period": analyst.PERIOD}


@app.get("/api/scope")
def scope():
    return retail_scope()


@app.post("/api/analyse")
def analyse(payload: Question):
    try:
        return analyst.analyse(payload.question)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


@app.get("/api/brief", response_class=HTMLResponse)
def executive_brief():
    """Generate an inspectable brief without writing files or retaining questions."""
    case = analyst.analyse(analyst.EXAMPLES[0])
    answers = [sql.Answer(f["id"], f["params"], f["rows"][0], f["sql"], f["answer"])
               for f in case["findings"]]
    return brief.render(answers)


app.mount("/mcp", mcp_app)
app.mount("/", StaticFiles(directory=WEB, html=True), name="dashboard")
