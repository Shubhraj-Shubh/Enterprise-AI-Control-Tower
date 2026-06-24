# mcp-servers/db_tools_server.py
import json
import os
from datetime import datetime
# NOTE: the commented-out "REAL PRODUCTION CODE" blocks below use
# `datetime.now(timezone.utc)` — uncomment `from datetime import timezone`
# alongside them if you enable those blocks.
from fastmcp import FastMCP

mcp = FastMCP("DB_Tools")
# Only go up ONE level to reach ai-control-tower root
base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

def _load_live(module: str):
    path = os.path.join(base_dir, "database", "live", f"{module}.live.json")
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f), path

def _atomic_write(data, path: str):
    """Write to a temp file then rename into place, so a concurrent reader
    (e.g. Next.js's 1s tick poll) never observes a half-written file."""
    tmp_path = path + ".tmp"
    with open(tmp_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
    os.replace(tmp_path, path)

def _save_live(data: dict, path: str):
    _atomic_write(data, path)

# NOTE ON PRODUCTION CODE BELOW: this server is the one exception to the
# "dummy tool" pattern used by the other mcp-servers/*.py files — its logic
# already really reads/writes state, just against a local JSON file instead
# of a real database. The commented blocks below show the swap to a real
# WMS/ERP-backed datastore (SQLAlchemy against a real issues/metrics schema),
# which is the actual production upgrade path for this server.

@mcp.tool()
def get_module_state(module: str) -> str:
    """Returns the full live state for a module."""
    # --- DUMMY (active): read straight from the local JSON file ---
    state, _ = _load_live(module)
    return json.dumps(state)

    # --- REAL PRODUCTION CODE (commented out) ---
    # TODO: Uncomment for Production. Requires `sqlalchemy` and a configured
    # DATABASE_URL pointing at the real operational datastore.
    #
    # from sqlalchemy import create_engine, text
    # engine = create_engine(os.environ["DATABASE_URL"])
    # with engine.connect() as conn:
    #     metrics = conn.execute(
    #         text("SELECT * FROM metrics WHERE module = :module"), {"module": module}
    #     ).mappings().all()
    #     issues = conn.execute(
    #         text("SELECT * FROM issues WHERE module = :module AND status != 'RESOLVED'"),
    #         {"module": module},
    #     ).mappings().all()
    # return json.dumps({"module": module, "metrics": {m["name"]: dict(m) for m in metrics}, "issues": [dict(i) for i in issues]})

@mcp.tool()
def update_metric(module: str, metric: str, new_value: float) -> str:
    """Updates a specific metric in the live database."""
    # --- DUMMY (active): mutate the local JSON file ---
    state, path = _load_live(module)
    state['metrics'][metric]['value'] = new_value
    state['metrics'][metric]['simState'] = "STABLE"
    state['metrics'][metric]['lastModifiedBy'] = "AGENT"
    _save_live(state, path)
    return json.dumps({"status": "SUCCESS", "newValue": new_value})

    # --- REAL PRODUCTION CODE (commented out) ---
    # TODO: Uncomment for Production.
    #
    # from sqlalchemy import create_engine, text
    # engine = create_engine(os.environ["DATABASE_URL"])
    # with engine.begin() as conn:
    #     conn.execute(
    #         text("""
    #             UPDATE metrics SET value = :value, sim_state = 'STABLE', last_modified_by = 'AGENT'
    #             WHERE module = :module AND name = :metric
    #         """),
    #         {"value": new_value, "module": module, "metric": metric},
    #     )
    # return json.dumps({"status": "SUCCESS", "newValue": new_value})

@mcp.tool()
def mark_issue_resolved(module: str, issue_id: str) -> str:
    """Marks a critical issue as resolved."""
    # --- DUMMY (active): mutate the local JSON file ---
    state, path = _load_live(module)
    for iss in state.get('issues', []):
        if iss['id'] == issue_id:
            iss['status'] = "RESOLVED"
            iss['resolutionMode'] = "AGENT"
    _save_live(state, path)
    return json.dumps({"status": "SUCCESS"})

    # --- REAL PRODUCTION CODE (commented out) ---
    # TODO: Uncomment for Production.
    #
    # from sqlalchemy import create_engine, text
    # engine = create_engine(os.environ["DATABASE_URL"])
    # with engine.begin() as conn:
    #     conn.execute(
    #         text("UPDATE issues SET status = 'RESOLVED', resolution_mode = 'AGENT' WHERE id = :id AND module = :module"),
    #         {"id": issue_id, "module": module},
    #     )
    # return json.dumps({"status": "SUCCESS"})

@mcp.tool()
def request_human_verification(module: str, issue_id: str) -> str:
    """Sets an issue to AWAITING_VERIFICATION pending human physical confirmation."""
    # --- DUMMY (active): mutate the local JSON file ---
    state, path = _load_live(module)
    for iss in state.get('issues', []):
        if iss['id'] == issue_id:
            iss['status'] = "AWAITING_VERIFICATION"
            iss['resolutionMode'] = "AGENT"
            if 'verification' not in iss:
                iss['verification'] = {}
            iss['verification']['status'] = "PENDING"
            iss['verification']['requestedAt'] = datetime.utcnow().isoformat() + "Z"
    _save_live(state, path)
    return json.dumps({"status": "SUCCESS", "message": "Verification requested from human."})

    # --- REAL PRODUCTION CODE (commented out) ---
    # TODO: Uncomment for Production. In a real deployment this would also
    # likely fire a notification (email/Slack) to whichever human is
    # responsible for confirming the physical action.
    #
    # from sqlalchemy import create_engine, text
    # engine = create_engine(os.environ["DATABASE_URL"])
    # with engine.begin() as conn:
    #     conn.execute(
    #         text("""
    #             UPDATE issues SET status = 'AWAITING_VERIFICATION', resolution_mode = 'AGENT',
    #                    verification_status = 'PENDING', verification_requested_at = :now
    #             WHERE id = :id AND module = :module
    #         """),
    #         {"id": issue_id, "module": module, "now": datetime.now(timezone.utc).isoformat()},
    #     )
    # return json.dumps({"status": "SUCCESS", "message": "Verification requested from human."})

@mcp.tool()
def append_resolution_log(module: str, issue_id: str, metric: str, mode: str, plan_text: str, before_val: float, after_val: float) -> str:
    """Appends the agent's action to the resolution log."""
    # --- DUMMY (active): append to the local JSON log file ---
    log_path = os.path.join(base_dir, "database", "live", "resolved-log.live.json")
    log_data = []
    if os.path.exists(log_path):
        with open(log_path, 'r', encoding='utf-8') as f:
            log_data = json.load(f)

    log_data.append({
        "id": issue_id,
        "module": module,
        "metric": metric,
        "mode": mode,
        "beforeValue": before_val,
        "afterValue": after_val,
        "planText": plan_text,
        "resolvedAt": datetime.utcnow().isoformat() + "Z"
    })

    _atomic_write(log_data, log_path)
    return json.dumps({"status": "SUCCESS"})

    # --- REAL PRODUCTION CODE (commented out) ---
    # TODO: Uncomment for Production. An append-only audit table needs no
    # temp-file/atomic-rename trick — a single INSERT is already atomic.
    #
    # from sqlalchemy import create_engine, text
    # engine = create_engine(os.environ["DATABASE_URL"])
    # with engine.begin() as conn:
    #     conn.execute(
    #         text("""
    #             INSERT INTO resolution_log (issue_id, module, metric, mode, before_value, after_value, plan_text, resolved_at)
    #             VALUES (:issue_id, :module, :metric, :mode, :before_val, :after_val, :plan_text, :resolved_at)
    #         """),
    #         {
    #             "issue_id": issue_id, "module": module, "metric": metric, "mode": mode,
    #             "before_val": before_val, "after_val": after_val, "plan_text": plan_text,
    #             "resolved_at": datetime.now(timezone.utc).isoformat(),
    #         },
    #     )
    # return json.dumps({"status": "SUCCESS"})

if __name__ == "__main__":
    mcp.run()
