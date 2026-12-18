"""Connects to every server in .mcp.json and exposes its tools to the LLM."""
import asyncio
import json, sys
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import get_default_environment, stdio_client
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client


class MCPTools:
    def __init__(self, path):
        with open(path) as f:
            self.servers = json.load(f)["mcpServers"]
        self.schemas, self.routes = [], {}

    async def __aenter__(self):
        self.stack = AsyncExitStack()
        for name, cfg in self.servers.items():
            try:
                if "url" in cfg:  # HTTP server
                    http = await self.stack.enter_async_context(create_mcp_http_client(headers=cfg.get("headers")))
                    transport = streamable_http_client(cfg["url"], http_client=http)
                else:  # local process talking over stdin/stdout
                    transport = stdio_client(StdioServerParameters(
                        command=cfg["command"], args=cfg.get("args", []),
                        env={**get_default_environment(), **cfg.get("env", {})}))
                streams = await self.stack.enter_async_context(transport)
                session = await self.stack.enter_async_context(ClientSession(streams[0], streams[1]))
                await session.initialize()
                for t in (await session.list_tools()).tools:
                    full = f"{name}__{t.name}"[:64]  # prefix avoids clashes between servers
                    self.routes[full] = (session, t.name)
                    self.schemas.append({"type": "function", "function": {
                        "name": full, "description": t.description or "", "parameters": t.input_schema}})
            except Exception as e:
                print(f"Warning: MCP server {name!r} skipped: {e!r}", file=sys.stderr)
        print(f"[{len(self.schemas)} MCP tools loaded]", file=sys.stderr)
        return self

    async def __aexit__(self, *exc):
        await self.stack.aclose()

    async def call(self, name, args):
        """Returns (text, is_error). Errors go back to the model so it can recover."""
        try:
            session, tool = self.routes[name]
            res = await asyncio.wait_for(
                session.call_tool(tool, json.loads(args or "{}")), timeout=30
            )
            text = "\n".join(c.text for c in res.content if c.type == "text")
            return text[:8000], bool(res.is_error)
        except asyncio.TimeoutError:
            return "Tool timed out", True
        except Exception as e:
            return f"Tool error: {e!r}", True
