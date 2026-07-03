import json
from typing import cast
from fastapi import APIRouter, HTTPException
from langchain_core.runnables import RunnableConfig
from graphs.state import ProposeRequest, ExecuteRequest, ChatRequest, AgentState, ChatState
from graphs.builder import agent_app, chat_app
from core.helpers import extract_text, load_data, save_live

router = APIRouter()

def _find_issue(live_state: dict, issue_id: str):
    return next((i for i in live_state.get("issues", []) if i["id"] == issue_id), None)

@router.post("/agent/propose")
def propose_resolution(req: ProposeRequest):
    try:
        thread_id = req.issue["id"]
        config: RunnableConfig = {"configurable": {"thread_id": thread_id}}
        initial_state = cast(AgentState, {"module": req.module, "issue": req.issue, "tool_trace": []})

        # Starts the graph. It will run load -> classify -> plan -> then STOP at interrupt_before!
        for event in agent_app.stream(initial_state, config=config):
            pass

        state = agent_app.get_state(config)
        state_vals = state.values or {}
        plan_text = state_vals.get("plan_text")
        scenarios = state_vals.get("scenarios", [])
        reasoning_trace = state_vals.get("reasoning_trace", [])
        legs = state_vals.get("legs", [])

        # Persist the staged multi-scenario plan onto the live issue itself
        live_state, _ = load_data(req.module)
        target = _find_issue(live_state, req.issue["id"])
        if target is not None:
            target["stagedPlan"] = plan_text
            target["scenarios"] = scenarios
            target["reasoningTrace"] = reasoning_trace
            target["legs"] = legs
            target["issueCategory"] = state_vals.get("issueCategory")
            target["requiresHumanVerification"] = state_vals.get("requiresHumanVerification")
            save_live(req.module, live_state)

        return {
            "planText": plan_text,
            "scenarios": scenarios,
            "reasoningTrace": reasoning_trace,
            "legs": legs
        }
    except Exception as e:
        print(f"Error in propose: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/agent/execute")
def execute_resolution(req: ExecuteRequest):
    """
    Advances the graph by exactly ONE human-approved unit of work per call:
    the first call runs prepare_tool_calls (builds the step queue from the chosen scenario)
    and pauses before the first tool; every call after that runs exactly one tool call
    (execute_step) and pauses again before the next one — genuine per-step HITL.
    """
    try:
        thread_id = req.issue["id"]
        config: RunnableConfig = {"configurable": {"thread_id": thread_id}}

        # 1. Fetch current state to see if checkpoint exists
        current_state = agent_app.get_state(config)

        # Plan text to run (use explicit planText or scenario title)
        plan_text = req.planText or (req.selectedScenario.get("title") if req.selectedScenario else "")

        if not current_state.values:
            # 🚨 CHECKPOINT LOST (Server Reloaded). Rebuild state!
            _, context = load_data(req.module)

            recovery_state = {
                "module": req.module,
                "issue": req.issue,
                "approved_plan_text": plan_text,
                "selected_scenario": req.selectedScenario,
                "selected_scenario_id": req.selectedScenarioId,
                "allowed_tools": context.get("allowedTools", []),
                "tool_trace": [],
                "pending_tools": [],
                "completed_tools": [],
                "legs": req.selectedScenario.get("legs", []) if req.selectedScenario else [],
            }
            agent_app.update_state(config, recovery_state, as_node="plan")
        else:
            # 🟢 Normal resume: update chosen scenario and plan text
            update_payload = {"approved_plan_text": plan_text}
            if req.selectedScenario:
                update_payload["selected_scenario"] = req.selectedScenario
                if req.selectedScenario.get("legs"):
                    update_payload["legs"] = req.selectedScenario["legs"]
            if req.selectedScenarioId:
                update_payload["selected_scenario_id"] = req.selectedScenarioId
            agent_app.update_state(config, update_payload)

        # 2. Stream graph forward by exactly one step
        try:
            for event in agent_app.stream(None, config=config):
                pass
        except Exception as e:
            print(f"Error mid-step in execute: {e}")
            return {
                "success": False,
                "status": "FALLBACK",
                "agentNote": f"The agent hit an unexpected error mid-step: {e}. Please use Manual resolution.",
                "toolTrace": cast(dict, agent_app.get_state(config).values).get("tool_trace", []),
            }

        state = agent_app.get_state(config)
        state_values = cast(dict, state.values)
        tool_trace = state_values.get("tool_trace", [])
        legs = state_values.get("legs", [])

        still_paused = bool(state.next)

        if still_paused:
            pending = state_values.get("pending_tools", [])
            next_tool = pending[0]["toolName"] if pending else None
            status = "AWAITING_NEXT_STEP"
        else:
            status = state_values.get("final_status", "RESOLVED")
            next_tool = None

        # Persist trace, legs, and status onto live issue
        live_state, _ = load_data(req.module)
        target = _find_issue(live_state, req.issue["id"])
        if target is not None:
            target["toolTrace"] = tool_trace
            target["nextTool"] = next_tool
            target["legs"] = legs
            if status == "RESOLVED":
                target["status"] = "RESOLVED"
                target["resolutionMode"] = "AGENT"
            elif status == "AWAITING_VERIFICATION":
                target["status"] = "AWAITING_VERIFICATION"
            elif status == "FALLBACK":
                target["agentNote"] = state_values.get("agent_note")
            save_live(req.module, live_state)

        return {
            "success": status != "FALLBACK",
            "status": status,
            "nextTool": next_tool,
            "agentNote": state_values.get("agent_note"),
            "toolTrace": tool_trace,
            "legs": legs,
        }
    except Exception as e:
        print(f"Error in execute: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    
    
@router.post("/chatbot/ask")
def chatbot_ask(req: ChatRequest):
    try:
        initial_state = cast(ChatState, {"module": req.module, "question": req.question})
        result = chat_app.invoke(initial_state)
        return {"answer": result.get("answer", ""), "toolTrace": result.get("tool_trace", [])}
    except Exception as e:
        print(f"Chatbot Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))