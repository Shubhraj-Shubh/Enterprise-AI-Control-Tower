"""The six graph nodes: load, classify, plan, prepare, execute, verify.

Two of them run behind an approval gate (prepare_tool_calls and execute_step), which is
why the graph is compiled with interrupt_before on exactly those two names.
"""

from graph import planner
from tools import registry
from tools.client import call_tool

SKU = "SKU-118"


def load_context_node(state):
    """Reads the live module state and the open shipments through the tool server."""
    live = call_tool("get_module_state", {"module": state["module"]})
    shipments = call_tool("get_shipments", {"sku": SKU}).get("shipments", [])
    return {"live": live, "shipments": shipments}


def classify_node(state):
    """Decides whether the breach is bad data or real stock, from the numbers."""
    stock = state["live"]["inventory"][SKU]
    gap = max(0, int(stock["committed"]) - int(stock["on_hand"]))
    rejected = int((state["live"].get("stock_upload") or {}).get("rejected_rows", 0))
    if gap > 0:
        return {"mode": "physical_action",
                "reason": f"{gap} units of {SKU} short at Mumbai (on hand {stock['on_hand']} vs "
                          f"committed {stock['committed']}), so the breach is real stock. The "
                          f"{rejected} rejected upload rows are a separate data issue."}
    if rejected:
        return {"mode": "data_correction",
                "reason": f"stock covers commitments; {rejected} rows were rejected by the upload, "
                          f"so the metric is reading bad data"}
    return {"mode": "physical_action", "reason": "no data error found, treating as a physical shortfall"}


def plan_node(state):
    """Builds three scored plans, and pulls the rates they use from the documents."""
    evidence = call_tool("query_documents",
                         {"question": "freight rate per kg road and air to Mumbai", "k": 2}).get("hits", [])
    scenarios = planner.build_scenarios(state)
    note = planner.narrate({**state, "scenarios": scenarios})
    return {"scenarios": scenarios, "evidence": evidence, "note": note}


def _args_for(step, selected, state):
    metric = state["issue"]["metric"]
    tool = step["intendedTool"]
    if tool == "append_resolution_log":
        return {"note": f"{selected['id']}: {step['description']}"}
    if tool == "update_metric":
        return {"metric": metric, "new_value": selected["fill_rate_after"],
                "reason": step["description"]}
    if tool == "mark_issue_resolved":
        return {"metric": metric, "final_value": selected["fill_rate_after"]}
    return {}


def prepare_tool_calls_node(state):
    """Turns the approved scenario into an ordered queue, filtered through the registry."""
    selected = state.get("selected") or next(s for s in state["scenarios"] if s["recommended"])
    names = [s["intendedTool"] for s in selected["steps"]]
    allowed = {t["name"] for t in registry.allowed_tools(names, readonly=False)}
    queue = [{"tool": s["intendedTool"], "args": _args_for(s, selected, state),
              "description": s["description"]}
             for s in selected["steps"] if s["intendedTool"] in allowed]
    return {"selected": selected, "pending": queue, "approved": False}


def execute_step_node(state):
    """Runs exactly one queued tool call, and refuses a mutating one without approval."""
    pending = list(state.get("pending") or [])
    if not pending:
        return {}
    step = pending.pop(0)
    if registry.is_mutating(step["tool"]) and not state.get("approved"):
        return {"pending": [], "final_status": "FALLBACK",
                "note": f"refused {step['tool']}: mutating tool without an approval"}

    result = call_tool(step["tool"], step["args"])
    trace = list(state.get("trace") or []) + [{"tool": step["tool"], "args": step["args"],
                                               "result": result}]
    completed = list(state.get("completed") or []) + [step]
    update = {"pending": pending, "completed": completed, "trace": trace, "approved": False}
    if result.get("status") != "SUCCESS":
        update.update({"pending": [], "final_status": "FALLBACK",
                       "note": f"{step['tool']} failed: {result.get('error')}"})
    return update


def verify_node(state):
    """Re-reads the metric and decides whether the incident is closed."""
    live = call_tool("get_module_state", {"module": state["module"]})
    metric = state["issue"]["metric"]
    value = live["metrics"][metric]["value"]
    warning = live["metrics"][metric]["thresholds"]["warning"]
    return {"live": live,
            "final_status": "RESOLVED" if value >= warning else "AWAITING_VERIFICATION",
            "note": f"{metric} is now {value} against a warning line of {warning}"}
