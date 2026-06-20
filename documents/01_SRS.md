# 01 — Software Requirements Specification
### Enterprise AI Control Tower — Supply-Chain Operations Twin

## 1. Problem Statement
Operations teams across Supply Chain, Inventory, Logistics, Procurement, and Warehouse Ops manage KPIs that drift out of healthy range in real time. Today, resolving a breach is either fully manual (slow, undocumented reasoning) or a black-box automation (no human checkpoint, no audit trail). This project prototypes a middle path: a **digital-twin dashboard** that simulates live KPI drift and breaches, paired with a **production-grade LangGraph agent** that proposes a resolution plan, then executes it **one tool call at a time**, with a human explicitly approving every single step before it runs.

The dashboard/database layer is intentionally a lightweight simulation (flat JSON files, deterministic drift math) — the point of the prototype is not to reproduce a real ERP, it's to prove out the **agent orchestration pattern**: classify → plan → per-step human approval → execute → verify, with a genuine audit trail and graceful failure handling.

## 2. User Roles
| Role | Description |
|---|---|
| **Operator / PM** | Single role for this prototype. Views KPI tiles and active issues, resolves issues either manually or via the agent, approves/rejects each agent step, confirms physical-world completion for PHYSICAL_ACTION issues, and can reset the simulation. |

No multi-tenant, multi-role, or authentication system exists in this version — out of scope by design (single-user local prototype).

## 3. Core Features
1. **Live simulation tick** — every module's metrics drift once per second; a metric crossing its critical threshold raises an `Issue`.
2. **Manual resolution** — a dynamic input (rendered per the metric's `dataType`: number, boolean, or string) lets the operator directly correct a metric; if it clears the threshold, the issue resolves immediately.
3. **Agentic resolution (HITL, step-by-step)** —
   - **Propose**: the agent classifies the issue (`DATA_CORRECTION` vs `PHYSICAL_ACTION`) and drafts a 2–4 step plan. Nothing executes yet.
   - **Execute, one step at a time**: clicking "Approve & Execute" advances the agent by exactly one unit of work — first building the concrete tool-call queue, then running one tool call per subsequent click. Each click shows the next pending tool by name (`Approve Next Step: update_metric`) before it runs.
   - **Full tool visibility**: every step's tool name, exact input, and raw output are shown in the UI trace — the operator never approves a step blind.
   - **Verification (for PHYSICAL_ACTION issues)**: once the agent has staged/dispatched a real-world action (e.g. a carrier dispatch, a vendor notification), the issue enters `AWAITING_VERIFICATION` — it only becomes `RESOLVED` after a human explicitly confirms the physical fact, or reopens it via reject.
   - **Failure handling**: if any step fails (tool error, LLM error), the queue aborts immediately, a plain-language error banner appears with a retry option, and the operator can always fall back to Manual resolution.
4. **Stateless chatbot** — a floating widget per page answers questions grounded in that page's live data and context. It is **strictly read-only**: it can read data and read-only tools (web search, currency lookup, carrier lookup) and may *propose* what should be done, but has no path to any mutating tool. It carries no conversation memory between questions.
5. **Reset simulation** — restores all 5 modules' live databases (and the resolved-issue log) from fixed master snapshots. Each master snapshot already ships with one pre-seeded, breached metric + an open issue per module, so a reset always yields an immediately demoable scenario, not an empty board.
6. **Resolution history** — every resolved issue (manual or agent) is appended to a persistent, append-only log, filterable per module, surviving server restarts (cleared only by Reset).

## 4. Diversified Mock Data Scenarios
Each module carries a genuinely different issue *shape*, not just different numbers — this is deliberate, so the same agent graph visibly behaves differently per page:

| Module | Seeded breach | Category | Distinguishing tool(s) |
|---|---|---|---|
| Supply Chain | `activeDisruptionAlerts` = 5 (critical > 4) | DATA_CORRECTION | `web_search` — grounds the plan in simulated external news before correcting |
| Inventory | `lineFillRate` = 89.4% (critical < 90) | DATA_CORRECTION | DB tools only — simplest page, no external dependency |
| Logistics | `pendingDeliveries` = 45 (critical > 40) | **PHYSICAL_ACTION** | `web_search` + `carrier_tracking_lookup` — a real dispatch must be confirmed by a human |
| Procurement | `pendingVendorConfirmation` = 6 (critical > 5) | **PHYSICAL_ACTION** | `currency_convert` + `vendor_comms_notify` — a real vendor reply must be confirmed |
| Warehouse Ops | `equipmentDowntime` = 4.5 hrs (critical > 4) | DATA_CORRECTION | DB tools only — fully internal, no physical-world lag |

Every module also has at least one non-percentage metric (days, count, $, hrs), forcing genuinely different tool reasoning and UI formatting rather than five copies of the same demo.

## 5. Non-Functional Requirements
- **Explainability** — every agent decision surfaces a human-readable plan and a full per-step trace (tool name, input, output); nothing is a black box.
- **Resilience** — the backend, LLM, or a single tool call can fail without taking down the rest of the app; Manual resolution always remains available.
- **Persistence boundary** — only the explicit Reset action clears state; a server/page reload never does.
- **Auditability** — every resolution (manual or agent, successful or fallback) is logged with before/after values, mode, and timestamp.

## 6. LangSmith 
LangSmith is also implemented for tracing and observability
