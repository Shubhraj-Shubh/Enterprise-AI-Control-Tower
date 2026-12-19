import json
from pathlib import Path

from graph.planner import build_scenarios

ROOT = Path(__file__).resolve().parents[1]


def _state():
    return {"live": json.loads((ROOT / "data" / "erp_state.json").read_text(encoding="utf-8")),
            "issue": json.loads((ROOT / "breach.json").read_text(encoding="utf-8"))}


def test_three_plans_one_recommendation():
    scenarios = build_scenarios(_state())
    assert [s["id"] for s in scenarios] == ["A", "B", "C"]
    assert sum(1 for s in scenarios if s["recommended"]) == 1


def test_scores_are_bounded_and_ordered_by_the_recommendation():
    scenarios = build_scenarios(_state())
    assert all(0.0 <= s["score"] <= 1.0 for s in scenarios)
    best = max(scenarios, key=lambda s: s["score"])
    assert best["recommended"]


def test_planner_is_deterministic():
    first = build_scenarios(_state())
    second = build_scenarios(_state())
    assert [s["score"] for s in first] == [s["score"] for s in second]
    assert [s["estimated_cost"] for s in first] == [s["estimated_cost"] for s in second]
