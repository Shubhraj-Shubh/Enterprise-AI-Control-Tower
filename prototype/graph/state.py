"""The state the graph carries between steps, and the checkpoint it lives in.

One incident is one checkpointed thread (thread_id = the incident id). The graph is
compiled with interrupt_before on the two approval gates, so the state at the moment of
a pause is written to SQLite and read back when the run resumes. Nothing about the
pause is simulated: the process can exit and the run can continue from the file.
"""

from typing import Any, Dict, List, Optional, TypedDict


class AgentState(TypedDict, total=False):
    incident_id: str
    module: str
    issue: Dict[str, Any]        # the incoming breach
    live: Dict[str, Any]         # metrics and inventory from the tool server
    shipments: List[Dict[str, Any]]
    mode: str                    # data_correction | physical_action
    reason: str                  # why the classifier chose that mode
    evidence: List[Dict[str, Any]]   # retrieved document sections, with citations
    scenarios: List[Dict[str, Any]]  # three scored plans
    selected: Optional[Dict[str, Any]]
    approved: bool               # set by the operator before a step runs
    pending: List[Dict[str, Any]]    # the queue of approved-but-not-run tool calls
    completed: List[Dict[str, Any]]
    trace: List[Dict[str, Any]]
    final_status: str            # RESOLVED | AWAITING_VERIFICATION | FALLBACK
    note: str
