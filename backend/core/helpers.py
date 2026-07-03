import json
import os
import sys
import asyncio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

def load_data(module: str):
    live_path = os.path.join(base_dir, "database", "live", f"{module}.live.json")
    context_path = os.path.join(base_dir, "context", f"{module}.context.json")
    with open(live_path, 'r', encoding='utf-8') as f:
        live_data = json.load(f)
    with open(context_path, 'r', encoding='utf-8') as f:
        context_data = json.load(f)
    return live_data, context_data

def atomic_write_json(path: str, data: dict):
    """Writes JSON to a temp file then renames it into place, so a concurrent
    reader (e.g. Next.js's tick poll) never sees a half-written file."""
    tmp_path = path + ".tmp"
    with open(tmp_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
    os.replace(tmp_path, path)

def save_live(module: str, data: dict):
    live_path = os.path.join(base_dir, "database", "live", f"{module}.live.json")
    atomic_write_json(live_path, data)

def extract_text(content) -> str:
    if isinstance(content, str): return content
    if isinstance(content, list): return " ".join([c.get("text", "") for c in content if isinstance(c, dict) and "text" in c])
    return str(content)

# --- REAL MCP CLIENT ---
sys.path.append(os.path.join(base_dir, "mcp-servers"))
try:
    from registry import TOOL_REGISTRY  # type: ignore
except ImportError:
    TOOL_REGISTRY = {}

class MCPClient:
    def get_allowed_tools(self, allowed_names, readonly=False):
        tools = []
        for name in allowed_names:
            if name in TOOL_REGISTRY:
                info = TOOL_REGISTRY[name]
                if readonly and info["mutates"]: continue
                tools.append({"name": name, "mutates": info["mutates"], "description": f"Executes {name}"})
        return tools

    async def _execute_async(self, tool_name, args):
        server_info = TOOL_REGISTRY.get(tool_name)
        if not server_info: return {"status": "FAILED", "error": "Tool not found in registry"}
        
        server_script = os.path.join(base_dir, "mcp-servers", f"{server_info['server']}.py")
        server_params = StdioServerParameters(command=sys.executable, args=[server_script])

        try:
            async with stdio_client(server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool(tool_name, arguments=args)
                    
                    if result.content and len(result.content) > 0:
                        content_item = result.content[0]
                        text_val = getattr(content_item, "text", "")
                        if text_val:
                            return json.loads(text_val)
                            
                    return {"status": "SUCCESS"}
        except Exception as e:
            return {"status": "FAILED", "error": str(e)}

    def execute_tool(self, tool_name, args):
        return asyncio.run(self._execute_async(tool_name, args))

mcp = MCPClient()