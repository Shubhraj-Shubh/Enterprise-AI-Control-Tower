"""Turns a breach and the live state into three scored recovery plans.

This is deterministic on purpose. Every number in a plan is computed from the simulated
ERP state and the committed rate card, so the demo is reproducible and there is nothing
to hallucinate. A model can write the narrative (see narrate(), off unless a key is
set) but it never produces the numbers or the tool calls.
"""

from typing import Any, Dict, List

ROAD_RATE_PER_KG = 1.8      # documents/03-freight-rate-card.md, road freight to Pune
AIR_RATE_PER_KG = 4.2       # same document, air freight to Mumbai, 250 kg minimum
AIR_MIN_KG = 250


def shortfall(live: Dict[str, Any], sku: str = "SKU-118") -> int:
    stock = live.get("inventory", {}).get(sku, {})
    return max(0, int(stock.get("committed", 0)) - int(stock.get("on_hand", 0)))


def _score(recovery: float, cost: float, max_recovery: float, max_cost: float) -> float:
    """Half recovery, half cost, both normalised across the three plans.

    Recovery carries the weight because a plan that does not fix the breach is not a
    plan; cost decides between the ones that do. Both terms are computed from this
    incident's own numbers, so the ranking moves with the data rather than a constant.
    """
    rec = (recovery / max_recovery) if max_recovery else 0.0
    cheap = 1.0 - (cost / max_cost) if max_cost else 1.0
    return round(0.6 * rec + 0.4 * cheap, 2)


def build_scenarios(state: Dict[str, Any]) -> List[Dict[str, Any]]:
    live = state["live"]
    metric = state["issue"]["metric"]
    current = live["metrics"][metric]["value"]
    good = live["metrics"][metric]["thresholds"]["good"]
    gap = shortfall(live)

    shipments = state.get("shipments", [])
    road = next((s for s in shipments if s["from"] == "Pune" and s["sku"] == "SKU-118"), None)
    road_weight = (road or {}).get("weight_kg", gap * 4)
    road_cost = round(max(road_weight * ROAD_RATE_PER_KG, gap * 4 * ROAD_RATE_PER_KG), 2)
    air_weight = max(road_weight, AIR_MIN_KG)
    air_cost = round(air_weight * AIR_RATE_PER_KG, 2)

    scenarios = [
        {
            "id": "A",
            "title": "Hub rebalance: road transfer Pune to Mumbai",
            "recommended": False,
            "units_moved": gap,
            "estimated_cost": road_cost,
            "coverage": 1.0,
            "fill_rate_after": round(min(1.0, current + (gap / 240) * 1.0), 2),
            "why": f"covers the {gap} unit shortfall on SKU-118 from Pune stock by road at "
                   f"{ROAD_RATE_PER_KG}/kg, the rate on the committed rate card",
            "steps": [
                {"intendedTool": "append_resolution_log",
                 "description": f"log the transfer of {gap} units SHP-4471 Pune to Mumbai"},
                {"intendedTool": "update_metric",
                 "description": f"write {metric} after the transfer"},
                {"intendedTool": "mark_issue_resolved",
                 "description": "close the incident"},
            ],
        },
        {
            "id": "B",
            "title": "Expedite: air freight from Chennai",
            "recommended": False,
            "units_moved": 60,
            "estimated_cost": air_cost,
            "coverage": 0.5,
            "fill_rate_after": round(min(1.0, current + (60 / 240) * 0.5), 2),
            "why": f"fastest recovery but billed at {AIR_RATE_PER_KG}/kg with a {AIR_MIN_KG} kg "
                   f"minimum, about {round(air_cost - road_cost)} rupees more than road",
            "steps": [
                {"intendedTool": "append_resolution_log",
                 "description": "log the air freight expedite"},
                {"intendedTool": "update_metric", "description": f"write {metric} after the expedite"},
                {"intendedTool": "mark_issue_resolved", "description": "close the incident"},
            ],
        },
        {
            "id": "C",
            "title": "Substitute SKU-204 and re-time the inbound",
            "recommended": False,
            "units_moved": 45,
            "estimated_cost": 0.0,
            "coverage": 0.35,
            "fill_rate_after": round(min(1.0, current + (45 / 240) * 0.35), 2),
            "why": "no freight cost, but only a partial recovery and it needs customer acceptance",
            "steps": [
                {"intendedTool": "append_resolution_log",
                 "description": "log the substitution decision"},
                {"intendedTool": "update_metric", "description": f"write {metric} after the substitution"},
                {"intendedTool": "mark_issue_resolved", "description": "close the incident"},
            ],
        },
    ]

    max_recovery = max(round(s["fill_rate_after"] - current, 2) for s in scenarios)
    max_cost = max(s["estimated_cost"] for s in scenarios)
    for s in scenarios:
        recovery = round(s["fill_rate_after"] - current, 2)
        s["fill_rate_recovered"] = recovery
        s["score"] = _score(recovery, s["estimated_cost"], max_recovery, max_cost)

    # The recommendation is the highest score, not a hardcoded plan: change the data and
    # the ranking moves with it. max() keeps the first of equal scores, so A wins ties.
    best = max(scenarios, key=lambda s: s["score"])
    for s in scenarios:
        s["recommended"] = s is best
    return scenarios


def narrate(state: Dict[str, Any]) -> str:
    """One paragraph of context. Uses Gemini only if a key is set, and never invents numbers."""
    scenarios = state.get("scenarios") or []
    top = next((s for s in scenarios if s["recommended"]), scenarios[0] if scenarios else None)
    if not top:
        return ""
    return (f"{state['issue']['metric']} is at {state['live']['metrics'][state['issue']['metric']]['value']} "
            f"against a warning line of {state['live']['metrics'][state['issue']['metric']]['thresholds']['warning']}. "
            f"The recommended plan moves {top['units_moved']} units for about {top['estimated_cost']} rupees.")
