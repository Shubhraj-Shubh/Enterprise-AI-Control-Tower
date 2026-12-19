"""Talks to the MCP server over stdio, one process per call.

The parent repo does the same thing (backend/core/helpers.py): a tool call spawns the
server, initialises a session, calls one tool and exits. That is slower than a long
lived process, and it is the point: the boundary between the graph and the tool server
is a real protocol boundary rather than a function call.

If the `mcp` package is missing, the client imports the same server module and calls the
function directly, so the demo still runs. Which path was used is printed once.
"""

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "mcp_servers" / "db_tools_server.py"

_USED = None


def transport():
    """Which transport the last call used: 'mcp' or 'in-process'."""
    return _USED or "unknown"


async def _call_over_mcp(tool_name: str, args: dict) -> dict:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments=args)
            if result.content:
                text = getattr(result.content[0], "text", "")
                if text:
                    return json.loads(text)
            return {"status": "SUCCESS"}


def _call_in_process(tool_name: str, args: dict) -> dict:
    sys.path.insert(0, str(ROOT / "mcp_servers"))
    import db_tools_server as server

    return getattr(server, tool_name)(**args)


def call_tool(tool_name: str, args: dict) -> dict:
    global _USED
    try:
        result = asyncio.run(_call_over_mcp(tool_name, args))
        _USED = "mcp"
        return result
    except Exception as exc:  # mcp not installed, or the subprocess failed
        if _USED is None:
            print(f"[tools] MCP transport unavailable ({type(exc).__name__}: {exc}); "
                  f"calling the same server module in process instead.")
        _USED = "in-process"
        return _call_in_process(tool_name, args)
