"""The whole prototype, in one command.

    python demo.py                 # runs end to end, approves each step automatically
    python demo.py --interactive   # stops at every approval gate and waits for Enter
    python demo.py --pick C        # choose a different scenario at the first gate
    python demo.py --keep-state    # do not reset the simulated ERP before running

Prints the story in order: breach, classification, three scored plans, the approval
gates, one tool call per approval, verification, then the retrieval evaluation.
"""

import argparse
import json
import shutil
import sys
import warnings
from pathlib import Path

# LangGraph prints a deprecation notice about a serialiser default when it is imported.
# It is not an error and it is not ours. LangChain installs its own warning filter during
# import, so this filter has to go in after that one and before the graph is imported.
import langchain_core  # noqa: F401,E402

warnings.filterwarnings("ignore", message=".*allowed_objects.*")

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from graph.build import build_graph, thread      # noqa: E402
from retrieval.evaluate import evaluate, table   # noqa: E402
from tools.client import transport               # noqa: E402

STATE = ROOT / "data" / "erp_state.json"
PRISTINE = ROOT / "data" / "erp_state.pristine.json"
CHECKPOINTS = ROOT / ".checkpoints.db"
BAR = "=" * 78


def title(text):
    print(f"\n{BAR}\n{text}\n{BAR}")


def gate(prompt, interactive):
    if interactive:
        input(f"\n>>> {prompt} Press Enter to approve, Ctrl+C to stop. ")
    else:
        print(f"\n>>> {prompt} auto-approved (run with --interactive to do it by hand)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pick", default="A", choices=["A", "B", "C"])
    parser.add_argument("--interactive", action="store_true")
    parser.add_argument("--keep-state", action="store_true")
    args = parser.parse_args()

    if not args.keep_state:
        shutil.copyfile(PRISTINE, STATE)
        if CHECKPOINTS.exists():
            CHECKPOINTS.unlink()
        print("[demo] reset the simulated ERP and removed the old checkpoint file")

    incident = json.loads((ROOT / "breach.json").read_text(encoding="utf-8"))
    graph = build_graph()
    config = thread(incident["module"] + "-" + incident["detected_at"])

    title("1. A KPI breach arrives")
    print(f"module      : {incident['module']}")
    print(f"metric      : {incident['metric']} = {incident['value']} "
          f"(warning line {incident['threshold']})")
    print(f"detected at : {incident['detected_at']}")
    print(f"note        : {incident['note']}")

    state = graph.invoke({"incident_id": config["configurable"]["thread_id"],
                          "module": incident["module"], "issue": incident}, config)

    title("2. The graph runs load_context, classify and plan, then stops at the first gate")
    metrics = state["live"]["metrics"]
    print(f"{'metric':<20}{'value':>8}{'warning':>10}{'good':>8}")
    for name, m in metrics.items():
        print(f"{name:<20}{m['value']:>8}{m['thresholds']['warning']:>10}{m['thresholds']['good']:>8}")
    print(f"\nclassification : {state['mode']}")
    print(f"reason         : {state['reason']}")

    title("3. Three scored recovery plans")
    print(f"{'id':<3}{'plan':<46}{'units':>6}{'cost':>8}{'fill':>7}{'score':>7}")
    for s in state["scenarios"]:
        print(f"{s['id']:<3}{s['title'][:45]:<46}{s['units_moved']:>6}{s['estimated_cost']:>8.0f}"
              f"{s['fill_rate_after']:>7}{s['score']:>7}")
    print("\nwhy the recommended one wins:")
    for s in state["scenarios"]:
        print(f"  {s['id']}: {s['why']}")
    if state.get("evidence"):
        print("\nrates cited from the committed documents:")
        for e in state["evidence"]:
            body = " ".join(line.strip() for line in e["text"].splitlines()
                            if not line.strip().startswith("#"))
            print(f"  [{e['doc_id']} > {e['section']}] {body[:110]}")

    print(f"\nthe graph is paused before 'prepare_tool_calls'; the state is on disk at "
          f"{CHECKPOINTS.name} ({CHECKPOINTS.stat().st_size} bytes)" if CHECKPOINTS.exists()
          else "\nthe graph is paused before 'prepare_tool_calls'")

    chosen = next((s for s in state["scenarios"] if s["id"] == args.pick), state["scenarios"][0])
    gate(f"Approve plan {chosen['id']}: {chosen['title']}?", args.interactive)
    graph.update_state(config, {"selected": chosen, "approved": False})

    title("4. Second gate: the plan becomes an ordered queue of tool calls")
    state = graph.invoke(None, config)
    pending = state.get("pending") or []
    print(f"queued {len(pending)} tool calls, none of them run yet:")
    for i, step in enumerate(pending, 1):
        print(f"  {i}. {step['tool']}  {json.dumps(step['args'])[:96]}")

    title("5. One tool call per approval")
    while True:
        snapshot = graph.get_state(config)
        queue = snapshot.values.get("pending") or []
        if not queue:
            break
        step = queue[0]
        print(f"\nnext: {step['tool']} -> {json.dumps(step['args'])[:110]}")
        gate(f"Approve this single step ({step['tool']})?", args.interactive)
        graph.update_state(config, {"approved": True})
        state = graph.invoke(None, config)
        result = (state.get("trace") or [{}])[-1].get("result", {})
        print(f"result: {json.dumps(result)[:150]}")
        print(f"left in queue: {len(state.get('pending') or [])}")

    title("6. Verification")
    print(f"status : {state.get('final_status')}")
    print(f"note   : {state.get('note')}")
    print("\nresolution log now in the simulated ERP:")
    for line in json.loads(STATE.read_text(encoding="utf-8")).get("resolutions", []):
        print(f"  - {line}")

    title("7. Retrieval evaluation over the committed documents")
    results, scored, skipped = evaluate()
    print(table(results))
    print(f"\n{scored} answerable questions scored, {skipped} unanswerable excluded.")
    print("Computed from this run: each retriever returns chunks, each chunk is matched")
    print("against the labelled evidence text, the metrics are averaged over the questions.")

    title("What just happened")
    print(f"tool transport      : {transport()} (mcp = a real stdio server process per call)")
    print("agent               : LangGraph StateGraph, 6 nodes, 2 interrupt_before gates")
    print("checkpoint          : SQLite, .checkpoints.db, thread = the incident id")
    print("plans               : computed from data/erp_state.json and the rate card, no model")
    print("evaluation          : 5 committed documents, 10 labelled questions, 4 retrievers")
    print("simulated           : the ERP data, the shipments, and the approval clicks")
    print("real                : the graph, the interrupts, the checkpoint, the MCP calls,")
    print("                      the mutates guard, and every number printed above")


if __name__ == "__main__":
    main()
