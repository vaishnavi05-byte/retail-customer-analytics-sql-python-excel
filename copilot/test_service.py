"""Contract tests for the HTTP dashboard and MCP tool clients."""
import asyncio
import json
import sys
import unittest
from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

from .api import app
from .routing import EXAMPLES


class ApiTests(unittest.TestCase):
    def test_web_service(self):
        with TestClient(app, base_url="http://127.0.0.1:8765") as client:
            self.assertEqual(client.get("/api/health").json()["status"], "ok")
            self.assertEqual(client.get("/api/scope").json()["examples"], list(EXAMPLES))
            for path in ("/", "/analyst-snapshot.json", "/api/brief", "/docs"):
                self.assertEqual(client.get(path).status_code, 200)
            report = client.get("/api/brief").text
            self.assertEqual(report.count("<details>"), 5)
            self.assertIn("45.05%", report)
            self.assertNotIn("£-", client.post("/api/analyse", json={"question":"Show monthly sales trends"}).text)
            data = client.post("/api/analyse", json={"question":"Top 47 SKUs"}).json()
            self.assertEqual(data["findings"][0]["params"], {"n": 47})
            for payload in [{"sql":"SELECT 1"}, {"question":" "}, {"question":"net sales", "db":"other"},
                            {"question":"forecast revenue"}, {"question":"z"*401}]:
                response = client.post("/api/analyse",json=payload)
                self.assertEqual(response.status_code,422)
                self.assertIsInstance(response.json()["detail"],str)
            self.assertEqual(client.get("/copilot/retail.db").status_code,404)
            self.assertEqual(client.get("/",headers={"Host":"example.org"}).status_code,400)


async def check_mcp(transport):
    async with transport as streams:
        async with ClientSession(*streams[:2], read_timeout_seconds=timedelta(seconds=25)) as client:
            await client.initialize()
            tools = (await client.list_tools()).tools
            assert {t.name for t in tools} == {"retail_scope","retail_analyse"}
            assert all(t.annotations.readOnlyHint for t in tools)
            scope = await client.call_tool("retail_scope",{})
            assert not scope.isError and "2011" in scope.content[0].text
            response = await client.call_tool("retail_analyse",{"question":"Top 100 SKUs"})
            assert not response.isError
            report = response.structuredContent or json.loads(response.content[0].text)
            assert "31.55%" in report["summary"] and report["findings"][0]["params"] == {"n":100}
            no = await client.call_tool("retail_analyse",{"question":"forecast revenue"})
            assert no.isError
            return report["engine"], report["summary"]


class McpTests(unittest.TestCase):
    def test_stdio_client(self):
        params = StdioServerParameters(command=sys.executable, args=["-m","copilot.mcp_server"],
                                       cwd=Path(__file__).resolve().parents[1])
        asyncio.run(check_mcp(stdio_client(params)))


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:8765/mcp/"
    print(asyncio.run(check_mcp(streamable_http_client(url))))
