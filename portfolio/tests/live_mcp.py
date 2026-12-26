"""Check streaming HTTP through the real MCP Python client."""
import asyncio
import json
from datetime import timedelta
import sys
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

async def check(url):
    async with streamable_http_client(url) as connection:
        async with ClientSession(*connection[:2],read_timeout_seconds=timedelta(seconds=20)) as client:
            await client.initialize()
            tools=(await client.list_tools()).tools
            assert {t.name for t in tools}=={"project_scope","analyse_project"}
            assert all(t.annotations.readOnlyHint for t in tools)
            for key in ["retail","delivery","hospital","pharma"]:
                s=await client.call_tool("project_scope", {"project":key})
                assert not s.isError
                info=s.structuredContent or json.loads(s.content[0].text)
                question=info["examples"][0]
                answer=await client.call_tool("analyse_project",{"project":key,"question":question})
                assert not answer.isError
                report=answer.structuredContent or json.loads(answer.content[0].text)
                assert report["findings"]
                print(key,report["engine"],report["summary"][:82])
            bad=await client.call_tool("analyse_project",{"project":"hospital","question":"forecast profits"})
            assert bad.isError

if __name__=="__main__":
    asyncio.run(check(sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:8787/mcp/"))
