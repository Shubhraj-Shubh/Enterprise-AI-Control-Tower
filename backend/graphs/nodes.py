import json
from typing import cast
from langchain_core.messages import SystemMessage, HumanMessage
from core.helpers import load_data, extract_text, mcp
from core.config import llm
from graphs.state import (
    AgentState, ChatState, ProposeOutput, IssueClassification,
    ExecuteToolCalls, ChatRouterDecision
)

# --- UNIFIED AGENT NODES ---

def load_context_node(state: AgentState):
    """Loads live data and context for the module."""
    live_state, context = load_data(state["module"])
    return {"live_snapshot": live_state, "context": context, "allowed_tools": context.get("allowedTools", [])}

def classify_node(state: AgentState):
    """Classifies if issue is purely DATA_CORRECTION or needs PHYSICAL_ACTION verification."""
    sys_prompt = "Classify the supply chain issue based on the provided conditions."
    user_prompt = f"Issue: {json.dumps(state['issue'])}\nRules: {json.dumps(state['context'].get('criticalConditions', []))}"
    
    structured_llm = llm.with_structured_output(IssueClassification)
    decision = cast(IssueClassification, structured_llm.invoke([SystemMessage(content=sys_prompt), HumanMessage(content=user_prompt)]))
    return {"issueCategory": decision.issueCategory, "requiresHumanVerification": decision.requiresHumanVerification}

def plan_node(state: AgentState):
    """Generates 3 scored resolution scenarios and an explainable reasoning trace without executing tools."""
    allowed_info = mcp.get_allowed_tools(state["allowed_tools"])
    sys_prompt = (
        "You are an ADVANCED OPERATIONS & DISRUPTION RECOVERY AGENT for an enterprise supply-chain digital twin. "
        "You must analyze the critical KPI breach and generate: \n"
        "1. An executive plan summary.\n"
        "2. A 5-step explainable reasoning trace (Step 1: Detect, Step 2: Forecast Impact & $ Exposure, "
        "Step 3: Generate Multi-Node Options, Step 4: Score Cost vs Fill Rate Recovery, Step 5: Recommend Scenarios).\n"
        "3. EXACTLY 3 distinct, actionable resolution scenarios for the human operator to choose from:\n"
        "   - Scenario A (is_recommended=True): Optimal Hub Rebalance & Lateral Transfers (restores fill rate, lowest net cost, incentive-safe with sender credit).\n"
        "   - Scenario B (is_recommended=False): Expedite Priority Air/Carrier Freight (highest fill rate, higher net cost, rapid dispatch).\n"
        "   - Scenario C (is_recommended=False): Compliant SKU Substitution / Re-timed Inbound (moderate fill recovery, lowest direct cost, requires compliance check).\n"
        f"Available FastMCP tools: {[t['name'] for t in allowed_info]}. "
        "Every scenario must include realistic estimated_cost, fill_rate_recovered, exposure_avoided, and ordered plan_steps. "
        "Nothing executes now; the operator will select and approve a scenario."
    )
    user_prompt = (
        f"Module: {state.get('module')}\n"
        f"Issue: {json.dumps(state['issue'])}\n"
        f"Context Conditions: {json.dumps(state['context'].get('criticalConditions', []))}\n"
        f"Possible Actions: {json.dumps(state['context'].get('possibleAgentActions', []))}\n"
        f"Custom Fields: {json.dumps(state['context'].get('customFields', {}))}"
    )
    
    structured_llm = llm.with_structured_output(ProposeOutput)
    result = cast(ProposeOutput, structured_llm.invoke([SystemMessage(content=sys_prompt), HumanMessage(content=user_prompt)]))
    
    # Identify the recommended scenario (or first scenario)
    rec_scenario = next((s for s in result.scenarios if s.is_recommended), result.scenarios[0] if result.scenarios else None)
    
    formatted_plan = f"{result.plan_summary}\n\n"
    if rec_scenario:
        formatted_plan += f"--- Recommended: {rec_scenario.title} ({rec_scenario.fill_rate_recovered} fill · {rec_scenario.estimated_cost}) ---\n"
        for step in rec_scenario.plan_steps:
            t_tag = f" [Tool: {step.intendedTool}]" if step.intendedTool else ""
            formatted_plan += f"{step.stepNumber}. {step.description}{t_tag}\n"
    
    scenarios_data = [s.model_dump() for s in result.scenarios]
    rec_legs = rec_scenario.legs if rec_scenario and rec_scenario.legs else []
    legs_data = [l.model_dump() if hasattr(l, "model_dump") else l for l in rec_legs]

    return {
        "plan_text": formatted_plan.strip(),
        "scenarios": scenarios_data,
        "reasoning_trace": result.reasoning_trace,
        "plan_steps": [st.model_dump() for st in rec_scenario.plan_steps] if rec_scenario else [],
        "legs": legs_data
    }

def _build_clean_args(t_name: str, raw_args: dict, state: AgentState, issue: dict,
                       module_name: str, metric_name: str, good_val: float, plan_to_run: str) -> dict:
    """
    🔥 BULLETPROOF AUTO-INJECTION 🔥
    FastMCP strictly rejects extra parameters and wrong data types.
    We explicitly rebuild the exact dictionary required for each known tool,
    instead of trusting the LLM's free-form JSON verbatim.
    """
    if t_name == "update_metric":
        return {
            "module": module_name,
            "metric": str(raw_args.get("metric", metric_name)),
            "new_value": float(raw_args.get("new_value", good_val))
        }
    elif t_name == "mark_issue_resolved":
        return {
            "module": module_name,
            "issue_id": str(issue.get("id", ""))
        }
    elif t_name == "request_human_verification":
        return {
            "module": module_name,
            "issue_id": str(issue.get("id", ""))
        }
    elif t_name == "append_resolution_log":
        return {
            "module": module_name,
            "issue_id": str(issue.get("id", "")),
            "metric": str(raw_args.get("metric", metric_name)),
            "mode": str(raw_args.get("mode", "AGENT")),
            "plan_text": str(raw_args.get("plan_text", plan_to_run)),
            "before_val": float(raw_args.get("before_val", issue.get("currentValue", 0.0))),
            "after_val": float(raw_args.get("after_val", good_val))
        }
    elif t_name == "currency_convert":
        return {
            "amount": float(raw_args.get("amount", 0.0)),
            "from_ccy": str(raw_args.get("from_ccy") or raw_args.get("from_currency", "USD")),
            "to_ccy": str(raw_args.get("to_ccy") or raw_args.get("to_currency", "USD")),
        }
    elif t_name == "carrier_tracking_lookup":
        return {
            "region": str(raw_args.get("region", "Unknown")),
            "units": int(float(raw_args.get("units", 0))),
        }
    elif t_name == "vendor_comms_notify":
        return {
            "vendorName": str(raw_args.get("vendorName") or state.get("context", {}).get("customFields", {}).get("primaryVendorName", "")),
            "message": str(raw_args.get("message", "")),
        }
    else:
        return raw_args  # For external tools like web_search


def prepare_tool_calls_node(state: AgentState):
    """
    Maps the human-selected scenario/plan to a concrete, ORDERED queue of tool calls.
    This runs once per resolution and builds `pending_tools`. Genuine step-by-step HITL
    then executes one tool at a time in execute_step_node.
    """
    plan_to_run = state.get("approved_plan_text") or state.get("plan_text") or ""
    module_name = state.get("module", "unknown")
    issue = state.get("issue", {})
    allowed_tools = state.get("allowed_tools", [])
    selected_scenario = state.get("selected_scenario")

    metric_name = issue.get("metric", "")
    live_metrics = state.get("live_snapshot", {}).get("metrics", {})
    good_val = live_metrics.get(metric_name, {}).get("thresholds", {}).get("good", 0.0)

    # If the chosen scenario already has explicit plan_steps with intendedTool, use them directly
    pending = []
    if selected_scenario and selected_scenario.get("plan_steps"):
        for step in selected_scenario["plan_steps"]:
            t_name = step.get("intendedTool")
            if t_name and t_name in allowed_tools:
                raw_args = {"metric": metric_name, "new_value": good_val, "plan_text": step.get("description", plan_to_run)}
                clean_args = _build_clean_args(t_name, raw_args, state, issue, module_name, metric_name, good_val, plan_to_run)
                pending.append({"toolName": t_name, "args": clean_args, "description": step.get("description")})
    
    # If pending is empty or no explicit steps matched, map using LLM
    if not pending:
        sys_prompt = (
            "You are an EXECUTION AGENT with full tool-calling capability, resuming after human approval "
            "of the plan below. Map it to the exact, ordered tool calls needed to carry it out.\n"
            f"Approved plan: '{plan_to_run}'\n"
            f"Allowed tools: {allowed_tools}. Provide exact inputs."
        )
        structured_llm = llm.with_structured_output(ExecuteToolCalls)
        tool_calls = cast(ExecuteToolCalls, structured_llm.invoke(sys_prompt))

        for call in tool_calls.tool_calls:
            clean_args = _build_clean_args(
                call.toolName, call.input, state, issue, module_name, metric_name, good_val, plan_to_run
            )
            pending.append({"toolName": call.toolName, "args": clean_args})

    # Prepare legs with initial STAGED status
    legs = state.get("legs", [])
    if not legs and selected_scenario and selected_scenario.get("legs"):
        legs = selected_scenario["legs"]

    return {
        "pending_tools": pending,
        "completed_tools": [],
        "tool_trace": [],
        "legs": legs,
        "final_status": None,
        "agent_note": None,
    }


def execute_step_node(state: AgentState):
    """
    Executes exactly ONE pending tool call, then hands control back to the
    graph's conditional edge. Because the graph is compiled with
    interrupt_before=["execute_step"], control pauses again before the NEXT
    step runs — so every individual tool call requires its own human
    approval, instead of the whole plan firing in one uninterruptible burst.

    On failure, the remaining queue is aborted (not silently continued) and
    a human-readable agent_note is set so the UI can show a clear error and
    let the user fall back to Manual resolution.
    """
    pending = list(state.get("pending_tools", []))
    completed = list(state.get("completed_tools", []))
    trace = list(state.get("tool_trace", []))

    if not pending:
        return {"pending_tools": [], "completed_tools": completed, "tool_trace": trace}

    step = pending.pop(0)
    t_name, clean_args = step["toolName"], step["args"]

    try:
        res = mcp.execute_tool(t_name, clean_args)
    except Exception as e:
        res = {"status": "FAILED", "error": str(e)}

    trace.append({"toolName": t_name, "input": clean_args, "status": res.get("status", "FAILED"), "output": res})
    completed.append(step)

    if res.get("status") != "SUCCESS":
        return {
            "pending_tools": [],  # abort remaining queue — don't run steps against a failed precondition
            "completed_tools": completed,
            "tool_trace": trace,
            "final_status": "FALLBACK",
            "agent_note": f"Step '{t_name}' failed: {res.get('error', 'Unknown error')}. Manual action is recommended for this issue.",
        }

    return {"pending_tools": pending, "completed_tools": completed, "tool_trace": trace}


def verify_node(state: AgentState):
    """Handles the physical verification branch if required."""
    trace = state.get("tool_trace", [])

    # A failed step already set a terminal FALLBACK status — pass through untouched.
    if state.get("final_status") == "FALLBACK":
        return {}

    if state.get("requiresHumanVerification"):
        verify_args = {"module": state["module"], "issue_id": str(state["issue"]["id"])}
        res = mcp.execute_tool("request_human_verification", verify_args)
        trace.append({"toolName": "request_human_verification", "input": verify_args, "status": res["status"], "output": res})
        return {"final_status": "AWAITING_VERIFICATION", "tool_trace": trace}
    return {"final_status": "RESOLVED"}

# --- CHATBOT NODES (STRICTLY READ-ONLY — see module docstring below) ---
# The chatbot is a separate agent role from the Execution Agents above: it may
# only READ state and read-only tools (mcp.get_allowed_tools(..., readonly=True)
# hard-drops any tool with mutates=True, independent of what the context file
# says — defense in depth, per HLD). It can analyze and *propose* a course of
# action in plain language, but it has no path to update_metric,
# mark_issue_resolved, append_resolution_log, request_human_verification, or
# vendor_comms_notify — those only exist on the Execution Agent's tool queue,
# gated behind per-step human approval (prepare_tool_calls_node/execute_step_node).

def chat_router_node(state: ChatState):
    live_state, context = load_data(state["module"])
    allowed_tools = mcp.get_allowed_tools(context.get("allowedTools", []), readonly=True)
    if not allowed_tools:
        return {"live_snapshot": live_state, "context": context, "route": "DIRECT"}

    prompt = (
        "You are a read-only routing assistant for an operations dashboard. Choose DIRECT unless the user explicitly needs a factual lookup that requires one of the allowed read-only tools. Never choose a mutating tool. If the question can be answered from the provided context, choose DIRECT."
        "You are a READ-ONLY analyst assistant. You never mutate data "
        " — only the separate Execution Agent (gated by human approval) "
        "can do that. "
        f"Available read-only tools: {[t['name'] for t in allowed_tools]}.\n"
        f"User Question: {state['question']}\nRespond with DIRECT or TOOL:<name>."
    )
    structured_llm = llm.with_structured_output(ChatRouterDecision)
    decision = cast(ChatRouterDecision, structured_llm.invoke(prompt))
    return {"live_snapshot": live_state, "context": context, "allowed_tools_readonly": allowed_tools, "route": decision.route, "tool_result": {"query": decision.tool_input} if decision.tool_input else {}}

def chat_tool_node(state: ChatState):
    route = state.get("route") or ""
    tool_res, trace = None, []
    if route.startswith("TOOL:"):
        tool_name = route.split(":")[1]
        query = (state.get("tool_result") or {}).get("query", state["question"])
        custom_fields = state.get("context", {}).get("customFields", {})

        if tool_name == "currency_convert":
            args = {
                "amount": 1.0,
                "from_ccy": custom_fields.get("primaryVendorCurrency", "USD"),
                "to_ccy": "USD",
            }
        elif tool_name == "carrier_tracking_lookup":
            args = {"region": custom_fields.get("primaryRegion", "Unknown"), "units": 0}
        else:
            args = {"query": query}

        res = mcp.execute_tool(tool_name, args)
        trace.append({"toolName": tool_name, "input": args, "status": res["status"], "output": res})
        tool_res = res
    return {"tool_result": tool_res, "tool_trace": trace}

def chat_responder_node(state: ChatState):
    prompt = (
        "You are a concise read-only assistant for an operations dashboard. Answer only the user's question using the provided context and any tool result. Do not mention internal graphs, checkpoints, thread IDs, MCP, routing, or hidden process. Do not explain your capabilities unless the user explicitly asks about them. If the answer is not fully supported by the data, say that you do not have enough data to confirm it. Keep the response to 2-3 short sentences.\n"
        "You are a READ-ONLY analyst assistant for a supply-chain operations twin. You may analyze "
        "the data below and PROPOSE what an operator or the Execution Agent could do next \n"
        f"Context: {json.dumps(state['context'])}\nLive: {json.dumps(state['live_snapshot'])}\n"
        f"Tool: {json.dumps(state.get('tool_result', {}))}\nQuestion: {state['question']}\n"
        "Keep it under 3 sentences."
    )
    response = llm.invoke(prompt)
    return {"answer": extract_text(response.content)}