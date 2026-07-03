from pydantic import BaseModel, Field
from typing import TypedDict, List, Optional, Dict, Any

# --- API Request Models ---
class ProposeRequest(BaseModel):
    module: str
    issue: dict

class ExecuteRequest(BaseModel):
    module: str
    issue: dict
    planText: Optional[str] = ""
    selectedScenarioId: Optional[str] = None
    selectedScenario: Optional[Dict[str, Any]] = None

class ResumeRequest(BaseModel):
    thread_id: str
    action: str = Field(description="'approve' or 'reject'")

class ChatRequest(BaseModel):
    module: str
    question: str

# --- LLM Structured Output Models ---
class PlanStep(BaseModel):
    stepNumber: int = Field(description="Step sequence number")
    description: str = Field(description="Short description of the action to take")
    intendedTool: Optional[str] = Field(description="Exact name of the tool to use, or None")

class RebalanceLeg(BaseModel):
    route: str = Field(description="Route description, e.g. 'DFW Hub -> Hughes Houston'")
    sku: str = Field(description="SKU and quantity description, e.g. '50-gal water heaters · 18 units · ETA 4h'")
    impact: str = Field(description="Impact note, e.g. '+$9.4K value saved'")
    status: str = Field(default="STAGED", description="Status: 'STAGED', 'EXECUTING', 'SUCCESS', or 'QUEUED'")

class ScenarioOption(BaseModel):
    id: str = Field(description="Unique identifier for the scenario, e.g. 'scenario_1'")
    title: str = Field(description="Concise strategy title, e.g. 'Hub Rebalance + 3 Lateral Transfers'")
    is_recommended: bool = Field(default=False, description="True if this is the optimizer's top recommended choice")
    summary: str = Field(description="1-2 sentence strategy explanation with operational upside")
    fill_rate_recovered: str = Field(description="Projected recovered fill rate, e.g. '96.1%'")
    estimated_cost: str = Field(description="Net operational cost, e.g. '$11.2K'")
    exposure_avoided: str = Field(description="Financial loss avoided, e.g. '$300K'")
    tradeoff_analysis: str = Field(description="Key trade-off explanation (e.g. 'Incentive-safe, sending branches credited, 4h ETA')")
    risk_level: str = Field(default="LOW", description="'LOW', 'MEDIUM', or 'HIGH'")
    plan_steps: List[PlanStep] = Field(description="Ordered tool execution steps for this specific scenario")
    legs: Optional[List[RebalanceLeg]] = Field(default=[], description="Physical or logical rebalancing legs")

class ProposeOutput(BaseModel):
    plan_summary: str = Field(description="Executive summary of the situation and recommendation")
    reasoning_trace: List[str] = Field(description="5 explainable reasoning steps: [1. Detect, 2. Forecast Impact, 3. Generate Options, 4. Score Cost/Service, 5. Recommend Scenarios]")
    scenarios: List[ScenarioOption] = Field(description="3 distinct candidate resolution scenarios scored for human review")

class IssueClassification(BaseModel):
    issueCategory: str = Field(description="Must be 'DATA_CORRECTION' or 'PHYSICAL_ACTION'")
    requiresHumanVerification: bool = Field(description="True ONLY if the issue requires a human to verify physical world completion")
    candidateToolCategories: List[str] = Field(description="Categories of tools needed (e.g., 'db', 'search')")

class ToolCallSpec(BaseModel):
    toolName: str = Field(description="Name of the tool to call")
    input: Dict[str, Any] = Field(description="JSON arguments for the tool")

class ExecuteToolCalls(BaseModel):
    tool_calls: List[ToolCallSpec] = Field(description="List of tool calls in exact execution order")

class ChatRouterDecision(BaseModel):
    route: str = Field(description="Must be exactly 'DIRECT' or 'TOOL:<tool_name>'")
    tool_input: Optional[str] = Field(description="The input query for the tool, if selected")

# --- Unified Graph States ---
class AgentState(TypedDict):
    module: str
    issue: dict
    live_snapshot: dict
    context: dict
    allowed_tools: List[str]
    tool_descriptions: List[dict]
    
    # Classification Phase
    issueCategory: Optional[str]
    requiresHumanVerification: bool
    
    # Propose Phase (Multi-Scenario)
    plan_text: Optional[str]
    plan_steps: List[dict]
    scenarios: List[dict]
    reasoning_trace: List[str]
    selected_scenario_id: Optional[str]
    selected_scenario: Optional[dict]
    legs: List[dict]
    retry_count: int
    valid: bool
    
    # Execute Phase — genuine step-by-step HITL:
    approved_plan_text: Optional[str]
    tool_calls_planned: List[dict]
    tool_trace: List[dict]
    retry_count_execute: int
    final_status: Optional[str]
    agent_note: Optional[str]
    new_value: Optional[float]

    pending_tools: List[dict]    # queue of {"toolName": str, "args": dict} not yet run
    completed_tools: List[dict]  # steps already executed (in order)

class ChatState(TypedDict):
    module: str
    question: str
    live_snapshot: dict
    context: dict
    allowed_tools_readonly: List[dict]
    route: Optional[str]
    tool_result: Optional[dict]
    tool_trace: List[dict]
    answer: Optional[str]