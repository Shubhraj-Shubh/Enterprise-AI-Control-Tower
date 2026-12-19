"""The tool registry, and the read-only guarantee it exists to enforce.

Every tool declares whether it mutates state. The graph asks this module what a caller
is allowed to run, so the rule lives in code rather than in a prompt: a tool marked
mutates=True is never offered to a read-only caller, and execute_step refuses to run
one if it somehow reaches the queue.
"""

TOOLS = {
    # Read-only
    "get_module_state": {"server": "db_tools_server", "mutates": False,
                         "description": "Current metrics and inventory for a module."},
    "get_shipments": {"server": "db_tools_server", "mutates": False,
                      "description": "Open shipments, optionally filtered by SKU."},
    "query_documents": {"server": "db_tools_server", "mutates": False,
                        "description": "Search the committed SOP, contract and rate-card documents."},
    # Mutating
    "update_metric": {"server": "db_tools_server", "mutates": True,
                      "description": "Write a corrected value for a metric."},
    "append_resolution_log": {"server": "db_tools_server", "mutates": True,
                              "description": "Append a note to the resolution log."},
    "mark_issue_resolved": {"server": "db_tools_server", "mutates": True,
                            "description": "Close the issue and stamp the resolution."},
}


def is_mutating(name):
    return bool(TOOLS.get(name, {}).get("mutates"))


def allowed_tools(names, readonly=False):
    """The tools a caller may see. A read-only caller never sees a mutating tool."""
    out = []
    for name in names:
        info = TOOLS.get(name)
        if not info:
            continue
        if readonly and info["mutates"]:
            continue
        out.append({"name": name, "mutates": info["mutates"], "description": info["description"]})
    return out
