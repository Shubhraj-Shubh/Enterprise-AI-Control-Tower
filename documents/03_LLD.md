# 03 — Low-Level Design
### Enterprise AI Control Tower — Supply-Chain Operations Twin

## 1. Data Models

### 1.1 Metric
```jsonc
{
  "value": 89.4,
  "unit": "%",                     // "%", "days", "count", "$", "hrs"
  "direction": "higher_is_better",  // or "lower_is_better"
  "dataType": "number",             // "number" | "boolean" | "string" — drives the frontend's
                                     // dynamic Manual Override input (number field, dropdown, text)
  "thresholds": { "good": 95, "moderate": 92, "critical": 90 },
  "simState": "STABLE",              // "STABLE" | "TRENDING" (asymptotic drift toward a target)
  "lastModifiedBy": "SYSTEM"          // "SYSTEM" | "MANUAL" | "AGENT"
}
```
`dataType` is what makes the Manual Override panel diversification-proof: every metric today is `"number"`, but the frontend already branches on `"boolean"` (renders a True/False dropdown) and `"string"` (plain text), with any unrecognized/missing value falling back to text — so a future metric of a different shape needs no frontend code change, only a data change.

### 1.2 Issue (the core unit that models diverse disruptions)
```jsonc
{
  "id": "iss_lg_014",
  "metric": "pendingDeliveries",
  "status": "OPEN",                 // OPEN → STAGED → AWAITING_VERIFICATION → RESOLVED
                                     //                 (or → FALLBACK/OPEN+agentNote on failure)
  "severity": "CRITICAL",
  "detectedAt": "2026-07-07T09:40:00Z",
  "currentValue": 45,
  "thresholdBreached": 40,
  "resolutionMode": null,            // null | "MANUAL" | "AGENT"
  "stagedPlan": null,                // human-readable plan text, set after Propose
  "issueCategory": null,             // "DATA_CORRECTION" | "PHYSICAL_ACTION", set by classify_node
  "requiresHumanVerification": null, // bool, set by classify_node
  "toolTrace": [],                   // [{toolName, input, output, status}], grows one entry per approved step
  "nextTool": null,                  // name of the next tool awaiting approval (persisted so a page
                                      // refresh mid-resolution still shows the correct button)
  "agentNote": null,                 // human-readable failure explanation, set only on FALLBACK
  "verification": {
    "status": "NOT_APPLICABLE",      // "NOT_APPLICABLE" | "PENDING" | "CONFIRMED" | "REJECTED"
    "requestedAt": null,
    "confirmedAt": null
  }
}
```
This single schema models both disruption shapes described in the SRS:
- **DATA_CORRECTION**: `requiresHumanVerification=false` → the graph's `verify` node sets `final_status=RESOLVED` directly once all tool calls succeed.
- **PHYSICAL_ACTION**: `requiresHumanVerification=true` → `verify` calls `request_human_verification`, setting `status=AWAITING_VERIFICATION`; only a human `POST /api/issue/verify` can move it to `RESOLVED` (or back to `OPEN` on reject).


### 1.3 Module database (`database/live/<module>.live.json`)
```jsonc
{
  "module": "logistics",
  "metrics": { "pendingDeliveries": { /* Metric */ }, /* ...other metrics */ },
  "issues": [ /* Issue[] */ ],
  "customFields": { "primaryRegion": "Gulf" }   // module-specific grounding data for prompts/tools
}
```
`database/master/<module>.master.json` is structurally identical and is what Reset copies over `live/`. Master files are pre-seeded with one breached metric + one `OPEN` issue per module (see SRS ) so Reset always yields a demoable state.

### 1.4 Context ("LLM brain") — `context/<module>.context.json`
```jsonc
{
  "module": "logistics",
  "displayName": "Logistics",
  "summary": "...",
  "uiDescription": "...",              // tells the chatbot what's rendered on screen right now
  "sop": "Standard Operating Procedure for Logistics issues: ...",  // strict, prescriptive reasoning
  "reasoningRules": ["Always call web_search before carrier_tracking_lookup ...", "..."],
  "kpis": [ { "metric", "label", "unit", "direction", "thresholds", "whyItMatters" } ],
  "criticalConditions": [ { "metric", "condition", "typicalCause", "issueCategory" } ],
  "possibleAgentActions": ["..."],
  "allowedTools": ["update_metric", "web_search", "carrier_tracking_lookup", "..."],
  "escalationPolicy": "If a step fails twice, ... fall back to Manual.",
  "customFields": { "primaryRegion": "Gulf" }
}
```
`criticalConditions[].issueCategory` is a *hint*, not a hard rule — `classify_node` is an LLM call that can override it if the live data suggests otherwise. `allowedTools` is the single source of truth `load_context_node` reads to build the tool list for both the Execution Agent and (filtered to read-only) the Chatbot.

## 2. API Endpoints

### 2.1 Next.js (`ai-control-tower/app/api/`) — thin, mostly deterministic
| Route | Method | LLM? | Purpose |
|---|---|---|---|
| `/api/tick` | POST | No | Drifts every metric for a module one step; opens a new issue on threshold breach. |
| `/api/reset` | POST | No | Copies all 5 `master/*.json` (+ resolved-log) over `live/*.json`. |
| `/api/issue/manual-resolve` | POST | No | Applies a `dataType`-aware manual value; resolves the issue if the metric clears its threshold. |
| `/api/issue/verify` | POST | No | Human confirm/reject for an `AWAITING_VERIFICATION` issue. |
| `/api/agent/resolve` | POST | Proxies | `mode: PROPOSE` → `/agent/propose`; `mode: EXECUTE` → `/agent/execute` (called once per step). |
| `/api/chat` | POST | Proxies | → `/chatbot/ask`. |

### 2.2 FastAPI (`backend/routers/agent_router.py`)
| Route | Request | Response |
|---|---|---|
| `POST /agent/propose` | `{module, issue}` | `{planText}` — also persists `stagedPlan`/`issueCategory`/`requiresHumanVerification` onto the issue |
| `POST /agent/execute` | `{module, issue, planText}` | `{success, status, nextTool, agentNote, toolTrace}` — `status` ∈ `AWAITING_NEXT_STEP \| RESOLVED \| AWAITING_VERIFICATION \| FALLBACK`; called repeatedly by the frontend until a terminal status |
| `POST /chatbot/ask` | `{module, question}` | `{answer, toolTrace}` — `toolTrace` has 0 or 1 entries, read-only tools only |

`agent/execute`'s single-endpoint-called-repeatedly design is deliberate: each call resumes the same LangGraph thread and advances by exactly one `interrupt_before`-gated unit of work, determined by inspecting `state.next` (non-empty = still paused, empty = reached `END`).

## 3. Agent Tool Definitions (`mcp-servers/`, registered in `registry.py`)

| Tool | Server | Mutates | Signature | Used by |
|---|---|---|---|---|
| `get_module_state` | `db_tools_server` | No | `(module: str) -> str` | Execution Agent (read state) |
| `update_metric` | `db_tools_server` | **Yes** | `(module, metric, new_value: float) -> str` | Execution Agent only |
| `mark_issue_resolved` | `db_tools_server` | **Yes** | `(module, issue_id) -> str` | Execution Agent only |
| `request_human_verification` | `db_tools_server` | **Yes** | `(module, issue_id) -> str` | Execution Agent only (via `verify_node`) |
| `append_resolution_log` | `db_tools_server` | **Yes** | `(module, issue_id, metric, mode, plan_text, before_val, after_val) -> str` | Execution Agent only |
| `web_search` | `web_search_server` | No | `(query: str) -> str` | Both (Execution + Chatbot, read-only) |
| `currency_convert` | `currency_server` | No | `(amount, from_ccy, to_ccy) -> str` | Both |
| `carrier_tracking_lookup` | `carrier_tracking_server` | No | `(region, units) -> str` | Both |
| `vendor_comms_notify` | `vendor_comms_server` | **Yes** | `(vendorName, message) -> str` | Execution Agent only |

The Chatbot's tool list is computed as `registry ∩ context.allowedTools`, then **hard-filtered to `mutates == False`** in code (`mcp.get_allowed_tools(..., readonly=True)`) — this filter is independent of the context file's contents, so a context-file typo can never accidentally grant the chatbot a mutating tool. Every dummy tool file also carries a commented-out, real production implementation (real HTTP calls / SQL) directly below the active dummy code, behind `# TODO: Uncomment for Production` — the swap to a real integration is a same-file, same-signature change.

## 4. Execution Trace Schema (full tool visibility)
Every entry appended to `Issue.toolTrace` (by `execute_step_node`, `verify_node`, or the chatbot's `chat_tool_node`) has the same shape, so the frontend renders them uniformly:
```jsonc
{ "toolName": "carrier_tracking_lookup", "input": { "region": "Gulf", "units": 30 },
  "status": "SUCCESS", "output": { "status": "SUCCESS", "dispatchId": "DSP-9921", "eta": "4h" } }
```
The frontend's Execution Trace panel renders, per step: the tool name, a formatted `input` block, a formatted `output` block, and a status badge — the operator can read exactly what the agent sent and got back before approving the next step, not just a pass/fail badge.
