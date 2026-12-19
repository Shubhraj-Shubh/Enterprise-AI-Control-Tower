import json
import tempfile
from pathlib import Path

from graph.build import build_graph, close_graph, thread

from graph.nodes import execute_step_node

ROOT = Path(__file__).resolve().parents[1]


def _incident():
    return json.loads((ROOT / "breach.json").read_text(encoding="utf-8"))


def test_graph_stops_at_the_first_gate(tmp_path):
    graph = build_graph(tmp_path / "cp.db")
    try:
        config = thread("test-gate")
        state = graph.invoke({"incident_id": "test-gate", "module": "logistics",
                              "issue": _incident()}, config)
        assert graph.get_state(config).next == ("prepare_tool_calls",)
        assert len(state["scenarios"]) == 3
        assert state["mode"] in {"physical_action", "data_correction"}
    finally:
        close_graph(graph)

def test_mutating_step_is_refused_without_approval():
    state = {"approved": False, "issue": {"metric": "fill_rate"},
             "pending": [{"tool": "update_metric", "args": {"metric": "fill_rate", "new_value": 1.0},
                          "description": "write the metric"}]}
    update = execute_step_node(state)
    assert update["final_status"] == "FALLBACK"
    assert "approval" in update["note"]
