"""The MCP tool server for the prototype's simulated ERP.

Runs over stdio, one process per client call, exactly like the servers in the parent
repo's mcp-servers/ folder. Every tool reads and writes prototype/data/erp_state.json,
which is the digital twin: no external service, no credentials, no network.

Nothing here prints to stdout, because stdout carries the MCP protocol.
"""

import json
import logging
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = ROOT / "data" / "erp_state.json"

# The MCP SDK logs every request at INFO; keep the demo output clean.
logging.getLogger("mcp").setLevel(logging.ERROR)

mcp = FastMCP("db_tools_server")


def _load():
    return json.loads(STATE_PATH.read_text(encoding="utf-8"))


def _save(state):
    tmp = STATE_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp.replace(STATE_PATH)


@mcp.tool()
def get_module_state(module: str) -> dict:
    """Current metrics and inventory for a module."""
    state = _load()
    return {"module": state["module"], "as_of": state["as_of"], "metrics": state["metrics"],
            "inventory": state["inventory"], "stock_upload": state.get("stock_upload")}


@mcp.tool()
def get_shipments(sku: str = "") -> dict:
    """Open shipments, optionally filtered by SKU."""
    state = _load()
    rows = [s for s in state["shipments"] if not sku or s["sku"] == sku]
    return {"count": len(rows), "shipments": rows}


@mcp.tool()
def update_metric(metric: str, new_value: float, reason: str = "") -> dict:
    """Write a corrected value for a metric. Mutating."""
    state = _load()
    if metric not in state["metrics"]:
        return {"status": "FAILED", "error": f"unknown metric '{metric}'"}
    before = state["metrics"][metric]["value"]
    state["metrics"][metric]["value"] = new_value
    _save(state)
    return {"status": "SUCCESS", "metric": metric, "before": before, "after": new_value,
            "reason": reason}


@mcp.tool()
def append_resolution_log(note: str) -> dict:
    """Append a note to the resolution log. Mutating."""
    state = _load()
    state.setdefault("resolutions", []).append(note)
    _save(state)
    return {"status": "SUCCESS", "entries": len(state["resolutions"]), "note": note}


@mcp.tool()
def mark_issue_resolved(metric: str, final_value: float) -> dict:
    """Close the issue and stamp the resolution. Mutating."""
    state = _load()
    state["resolved"] = {"metric": metric, "final_value": final_value}
    _save(state)
    return {"status": "SUCCESS", "resolved": state["resolved"]}


@mcp.tool()
def query_documents(question: str, k: int = 3) -> dict:
    """Search the committed SOP, contract, rate-card and policy documents."""
    sys.path.insert(0, str(ROOT))
    from retrieval.index import build_pipelines

    hits = build_pipelines()["structure_hybrid_rrf"].search(question, k)
    return {"count": len(hits),
            "hits": [{"doc_id": h["doc_id"], "section": h["section"], "text": h["text"][:300]}
                     for h in hits]}


if __name__ == "__main__":
    mcp.run()
