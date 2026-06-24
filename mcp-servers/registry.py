# mcp-servers/registry.py

TOOL_REGISTRY = {
    "get_module_state":           {"server": "db_tools_server", "transport": "local-stdio", "mutates": False},
    "update_metric":              {"server": "db_tools_server", "transport": "local-stdio", "mutates": True},
    "mark_issue_resolved":        {"server": "db_tools_server", "transport": "local-stdio", "mutates": True},
    "append_resolution_log":      {"server": "db_tools_server", "transport": "local-stdio", "mutates": True},
    "request_human_verification": {"server": "db_tools_server", "transport": "local-stdio", "mutates": True},
    
    "web_search":                 {"server": "web_search_server", "transport": "local-stdio", "mutates": False},
    "currency_convert":           {"server": "currency_server", "transport": "local-stdio", "mutates": False},
    "carrier_tracking_lookup":    {"server": "carrier_tracking_server", "transport": "local-stdio", "mutates": False},
    "vendor_comms_notify":        {"server": "vendor_comms_server", "transport": "local-stdio", "mutates": False},
}