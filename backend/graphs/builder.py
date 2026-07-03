import os
import sqlite3
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver

from graphs.state import AgentState, ChatState
from graphs.nodes import (
    load_context_node, classify_node, plan_node,
    prepare_tool_calls_node, execute_step_node, verify_node,
    chat_router_node, chat_tool_node, chat_responder_node
)

# Create a local database file in the backend folder
db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "checkpoints.db"))
conn = sqlite3.connect(db_path, check_same_thread=False)
memory = SqliteSaver(conn)

# --- THE UNIFIED AGENT GRAPH (v3) — genuine step-by-step HITL ---
agent_workflow = StateGraph(AgentState)

# 1. Propose Phase
agent_workflow.add_node("load_context", load_context_node)
agent_workflow.add_node("classify", classify_node)
agent_workflow.add_node("plan", plan_node)

# 2. Execute Phase — prepare_tool_calls builds the queue ONCE; execute_step
#    pops and runs exactly ONE tool call per graph resume, looping back on
#    itself until the queue is empty (or a step fails).
agent_workflow.add_node("prepare_tool_calls", prepare_tool_calls_node)
agent_workflow.add_node("execute_step", execute_step_node)
agent_workflow.add_node("verify", verify_node)

def route_after_step(state: AgentState):
    """After running one tool call: loop back for the next approval, or finish."""
    if state.get("pending_tools"):
        return "execute_step"
    return "verify"

# Flow logic
agent_workflow.set_entry_point("load_context")
agent_workflow.add_edge("load_context", "classify")
agent_workflow.add_edge("classify", "plan")

# Graph will naturally PAUSE here after planning, waiting for human approval
agent_workflow.add_edge("plan", "prepare_tool_calls")
agent_workflow.add_edge("prepare_tool_calls", "execute_step")
agent_workflow.add_conditional_edges("execute_step", route_after_step, {"execute_step": "execute_step", "verify": "verify"})
agent_workflow.add_edge("verify", END)

agent_app = agent_workflow.compile(
    checkpointer=memory,
    # HITL Pause Boundaries: once before building the tool-call queue (the
    # original Propose -> Execute gate), and once before EVERY individual
    # tool call (the new per-step gate). Each resume of the graph therefore
    # advances by exactly one human-approved unit of work.
    interrupt_before=["prepare_tool_calls", "execute_step"]
)

# --- CHATBOT GRAPH ---
def route_chat(state: ChatState):
    route = state.get("route") or ""
    if route.startswith("TOOL:"):
        return "tool_node"
    return "responder"

chat_workflow = StateGraph(ChatState)
chat_workflow.add_node("router", chat_router_node)
chat_workflow.add_node("tool_node", chat_tool_node)
chat_workflow.add_node("responder", chat_responder_node)

chat_workflow.set_entry_point("router")
chat_workflow.add_conditional_edges("router", route_chat)
chat_workflow.add_edge("tool_node", "responder")
chat_workflow.add_edge("responder", END)
chat_app = chat_workflow.compile()