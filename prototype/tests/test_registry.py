from tools import registry


def test_every_tool_declares_the_mutates_flag():
    for name, spec in registry.TOOLS.items():
        assert "mutates" in spec, f"{name} is missing a mutates flag"
        assert isinstance(spec["mutates"], bool)


def test_writes_are_marked_mutating_and_reads_are_not():
    assert registry.is_mutating("update_metric")
    assert registry.is_mutating("append_resolution_log")
    assert registry.is_mutating("mark_issue_resolved")
    assert not registry.is_mutating("get_module_state")
    assert not registry.is_mutating("get_shipments")
    assert not registry.is_mutating("query_documents")


def test_readonly_plans_drop_every_mutating_tool():
    names = ["get_module_state", "update_metric", "query_documents", "mark_issue_resolved"]
    kept = [t["name"] for t in registry.allowed_tools(names, readonly=True)]
    assert kept == ["get_module_state", "query_documents"]
