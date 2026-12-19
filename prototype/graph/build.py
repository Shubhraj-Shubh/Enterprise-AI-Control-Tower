"""Compiles the graph with the two approval gates and a SQLite checkpointer.

interrupt_before is what makes the pause real: LangGraph writes the state to SQLite and
returns. The next invoke(None, config) continues from that exact point, in this process
or in a different one.
"""

import sqlite3
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, StateGraph

from graph.nodes import (classify_node, execute_step_node, load_context_node, plan_node,
                         prepare_tool_calls_node, verify_node)
from graph.state import AgentState

ROOT = Path(__file__).resolve().parents[1]
GATES = ["prepare_tool_calls", "execute_step"]


def build_graph(db_path=None):
    path = Path(db_path) if db_path else ROOT / ".checkpoints.db"
    conn = sqlite3.connect(str(path), check_same_thread=False)
    saver = SqliteSaver(conn)

    graph = StateGraph(AgentState)
    graph.add_node("load_context", load_context_node)
    graph.add_node("classify", classify_node)
    graph.add_node("plan", plan_node)
    graph.add_node("prepare_tool_calls", prepare_tool_calls_node)
    graph.add_node("execute_step", execute_step_node)
    graph.add_node("verify", verify_node)

    graph.set_entry_point("load_context")
    graph.add_edge("load_context", "classify")
    graph.add_edge("classify", "plan")
    graph.add_edge("plan", "prepare_tool_calls")
    graph.add_edge("prepare_tool_calls", "execute_step")
    graph.add_conditional_edges("execute_step",
                                lambda s: "execute_step" if s.get("pending") else "verify",
                                {"execute_step": "execute_step", "verify": "verify"})
    graph.add_edge("verify", END)

    return graph.compile(checkpointer=saver, interrupt_before=GATES)


def thread(incident_id):
    return {"configurable": {"thread_id": incident_id}}

def close_graph(graph):
    saver = getattr(graph, "checkpointer", None)
    conn = getattr(saver, "conn", None)
    if conn is not None:
        conn.close()
