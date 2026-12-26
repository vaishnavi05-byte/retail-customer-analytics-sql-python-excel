"""Read-only production API. Only aggregate questions and the retail brief are public."""
import os
from pathlib import Path
import sys
import sqlite3

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "portfolio"))
os.environ["RETAIL_MODEL_DIR"] = str(ROOT / "portfolio" / "model")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
from analysis import PROJECTS, routing, run, scope
from copilot import analyst, brief
from copilot.retail_copilot import Answer

app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=[
    "https://olist-operations-studio.vercel.app","https://retail-customer-studio.vercel.app"
],allow_methods=["GET","POST"],allow_headers=["content-type"])


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1,max_length=400)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size=request.headers.get("content-length","0")
        if not size.isdecimal() or len(size)>8 or int(size)>4096:
            return JSONResponse({"detail":"Submit one short question."},status_code=413)
        if request.headers.get("content-type","").partition(";")[0].lower()!="application/json":
            return JSONResponse({"detail":"Use JSON."},status_code=415)
        if len(await request.body())>4096:
            return JSONResponse({"detail":"Submit one short question."},status_code=413)
    response=await call_next(request)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, error):
    return JSONResponse({"detail":"Enter a question of up to 400 characters."},status_code=422)


@app.exception_handler(analyst.InvalidSnapshot)
@app.exception_handler(sqlite3.DatabaseError)
async def data_unavailable(request,error):
    return JSONResponse({"detail":"The reporting data are unavailable."},status_code=503)


def check(project):
    if project not in PROJECTS:
        raise HTTPException(404,"Unknown project.")
    if routing.get_router().name != "Local MiniLM":
        raise HTTPException(503, "The language model is unavailable.")


@app.get("/{route:path}")
def metadata(project: str="retail", report: bool=False):
    check(project)
    if report:
        if project!="retail":
            raise HTTPException(404,"The executive brief is for retail.")
        data=run(project,analyst.EXAMPLES[0])
        answers=[Answer(f["id"],f["params"],f["rows"][0],f["sql"],f["answer"]) for f in data["findings"]]
        return HTMLResponse(brief.render(answers))
    return {**scope(project),"engine":"MiniLM"}


@app.post("/{route:path}")
def investigate(payload: Question,project: str="retail"):
    check(project)
    try:
        return {**run(project,payload.question),"engine":"MiniLM"}
    except ValueError as error:
        raise HTTPException(422,str(error)) from error
