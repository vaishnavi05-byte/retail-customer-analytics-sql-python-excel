"""Read-only retail tools for MCP over stdio or the local FastAPI mount."""
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .analyst import EXAMPLES, PERIOD, analyse
from .routing import get_router

server = FastMCP("Retail Customer Analytics", host="127.0.0.1", stateless_http=True,
                 json_response=True, streamable_http_path="/", max_request_body_size=16384,
                 instructions="Use retail_scope first. Only report facts from the returned evidence.")
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True,
                            openWorldHint=False)


@server.tool(annotations=READ_ONLY)
def retail_scope() -> dict:
    """Obtain date coverage, units, available analyses and example questions."""
    return {"period": PERIOD, "engine": get_router().name, "examples": list(EXAMPLES),
            "additional_topics": ["RFM segments", "monthly sales trends", "90-day cohorts", "retention priorities"],
            "units": "GBP in summaries, integer pence for money in SQL rows",
            "scope": "All markets combined. Historical transactions only. No individual records."}


@server.tool(annotations=READ_ONLY)
def retail_analyse(question: str) -> dict:
    """Answer one retail question with validated SQL, parameter bindings, evidence and caveats."""
    return analyse(question)


if __name__ == "__main__":
    # Initialise native inference libraries on the main thread before the IO loop.
    import os
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(key, "1")
    get_router()
    server.run(transport="stdio")
