"""MCP client side. The agent only sees list() and call(), so any MCP server can be plugged in."""
import json, os, sys
from contextlib import asynccontextmanager
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from .llm.base import ToolSpec

class McpTools:
    def __init__(self, session):
        self.session = session

    async def list(self):
        return [ToolSpec(t.name, t.description or "", t.inputSchema) for t in (await self.session.list_tools()).tools]

    async def call(self, name, args):
        result = await self.session.call_tool(name, args)
        text = "".join(c.text for c in result.content if c.type == "text")
        if result.isError:
            return {"error": text}
        try:
            return json.loads(text)
        except ValueError:
            return {"text": text}

@asynccontextmanager
async def mcp_tools(command=sys.executable, args=("-m", "voiceagent.mcp_server")):
    # pass only what the server needs, never the LLM API key
    env = {k: os.environ[k] for k in ("DATA_DIR", "PATH", "SYSTEMROOT", "PYTHONPATH") if k in os.environ}
    async with stdio_client(StdioServerParameters(command=command, args=list(args), env=env)) as (r, w):
        async with ClientSession(r, w) as session:
            await session.initialize()
            yield McpTools(session)
