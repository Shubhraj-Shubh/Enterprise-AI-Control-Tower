# 02 — High-Level Design
### Enterprise AI Control Tower — Supply-Chain Operations Twin

## 1. System Architecture

```
┌─────────────────────┐        ┌──────────────────────────┐
│  ai-control-tower/    │        │  backend/                  │
│  (Next.js, dummy)      │──HTTP──▶  (FastAPI + LangGraph,       │
│  - 5 module pages       │        │   production-grade agent)    │
│  - thin API routes        │◀──JSON──                             │
└─────────┬───────────┘        └───────────┬──────────────┘
          │ direct fs read/write             │ stdio subprocess per tool call
          ▼                                   ▼
┌─────────────────────┐        ┌──────────────────────────┐
│  database/            │        │  mcp-servers/               │
│  master/ (fixed)        │        │  db_tools_server.py           │
│  live/ (mutable)          │◀───────  currency_server.py             │
└─────────────────────┘  writes  carrier_tracking_server.py       │
          ▲                       web_search_server.py             │
          │ read (context)         vendor_comms_server.py           │
┌─────────────────────┐        └──────────────────────────┘
│  context/              │
│  5 per-module "brain" files │ — SOPs, reasoning rules, allowed tools
└─────────────────────┘
```

**Key idea (unchanged from the original design):** the Next.js frontend never talks to the LLM or MCP directly — it only calls its own thin API routes, which either mutate the JSON "database" directly (tick, manual-resolve, reset — all deterministic, no reasoning needed) or proxy to the FastAPI backend (propose, execute, chat — anything that needs an LLM).

## 2. Request Flow — Step-by-Step Agent Execution

```
1. User clicks "Resolve with Agent"
   Frontend → POST /api/agent/resolve {mode: PROPOSE}
     → Next.js proxies → FastAPI /agent/propose
       → LangGraph: load_context → classify → plan, then PAUSES
         (interrupt_before=["prepare_tool_calls"])
       → stagedPlan + issueCategory persisted onto the issue in live.json
     → Frontend shows the plan; nothing has executed yet

2. User clicks "Approve & Execute" (repeated, once per step)
   Frontend → POST /api/agent/resolve {mode: EXECUTE}
     → FastAPI /agent/execute → resumes the SAME LangGraph thread
       → advances EXACTLY one unit of work:
         - 1st call: prepare_tool_calls_node builds the ordered tool queue,
           pauses before the first call
         - every call after: execute_step_node runs ONE tool via the MCP
           client (a fresh stdio subprocess per call), pauses before the next
       → tool_trace (toolName + input + output) persisted onto the issue
     → Frontend shows "Approve Next Step: <tool>" until the graph reaches
       a terminal state: RESOLVED, AWAITING_VERIFICATION, or FALLBACK

3. (PHYSICAL_ACTION only) Human confirms or rejects the real-world action
   Frontend → POST /api/issue/verify {decision: CONFIRMED | REJECTED}
     → Next.js route only (no LLM) → flips status directly in live.json
```

## 3. LLM Orchestration (LangGraph)

Single stateful graph per resolution, keyed by `thread_id = issue.id`, checkpointed to SQLite so it survives `uvicorn --reload`:

```
load_context → classify → plan → prepare_tool_calls → execute_step → verify → END
                                                        ▲______|
                          (loops back until pending_tools is empty)
```

`interrupt_before=["prepare_tool_calls", "execute_step"]` is what makes this **genuine step-by-step HITL** rather than a single bulk approval: the graph physically cannot proceed past either boundary without an explicit resume call from the frontend. A failed tool call inside `execute_step` clears the remaining queue and sets a terminal `FALLBACK` status with a human-readable note — it does not silently continue running steps against a broken precondition.

prepare_tool_calls builds the queue ONCE; execute_step pops and runs exactly ONE tool call per graph resume, looping back on itself until the queue is empty (or a step fails).

Two agent *roles* exist, deliberately separated at the prompt level:
- **Execution Agents** (`plan_node`, `prepare_tool_calls_node`, `execute_step_node`) — full tool-calling capability (DB mutation, web search, currency, carrier, vendor comms), but every action is staged behind human approval before it runs.
- **Chatbot Agent** (`chat_router_node`, `chat_tool_node`, `chat_responder_node`) — hard-restricted to read-only tools (`mcp.get_allowed_tools(..., readonly=True)` drops any `mutates=True` tool regardless of what the context file claims — defense in depth), and its prompts explicitly instruct it to never claim to have executed or changed anything. It has no checkpointer (fully stateless, one-shot per question).

## 4. Technology & Architecture Justification 

| Decision | Why this | Why not the alternative |
|---|---|---|
| **LangGraph over plain LangChain agent loop** | We need a durable, resumable, multi-turn approval flow (propose → N execute clicks → verify) that survives server restarts. LangGraph's checkpointer + `interrupt_before` gives this natively. | A plain agent-executor loop has no first-class pause/resume primitive — building step-by-step HITL on top of it would mean hand-rolling our own state machine and persistence, which is exactly what LangGraph already is. |
| **FastMCP (stdio, one subprocess per tool call) over an in-process tool registry** | Enforces a hard process boundary between "the agent decided to do X" and "X actually happened" — the tool's own strict Pydantic schema rejects malformed calls before they can touch the database, and swapping a dummy tool for a real integration later is a one-file change, not a redesign. | An in-process function-call registry is faster (no subprocess spin-up) but blurs the boundary: a bug in the agent's Python code could directly corrupt shared state with no schema gate. For a prototype proving the *pattern*, the isolation is worth the latency. |
| **SQLite checkpointer over in-memory** | `uvicorn --reload` (used during development) restarts the Python process on every file save. An in-memory checkpointer would silently lose every in-flight approval thread. SQLite persists across restarts with zero extra infrastructure. | A production system might use Postgres for concurrent access, but for a single-user local prototype SQLite is the simplest thing that is still actually durable. |
| **Flat JSON files for the "database" over a real DB** | The frontend and data layer are explicitly out of scope for production-grade rigor — the goal is to demo the *agent* pattern. JSON files make `master → live` reset trivial (one file copy) and require no setup. | A real database would add real integrity guarantees, but also infrastructure the prototype doesn't need; the atomic-write (temp file + `os.replace`) pattern already closes the one race that matters (a poller reading mid-write). |
| **Next.js API routes as a thin proxy, never touching the LLM** | Keeps a clean audit boundary: only `backend/` ever calls the LLM or MCP tools. The frontend can be "dummy" by design without weakening that boundary. | Calling the LLM directly from Next.js would work, but breaks the intended separation between "orchestration" (Python/LangGraph) and "presentation" (Next.js), and would duplicate agent logic in two languages. |
| **Per-step interrupt boundaries over a single "propose once, execute all" gate** | The original single-gate design meant one click ran an entire multi-tool plan uninterruptibly — if step 2 of 4 misbehaved, the human found out only after the fact. Pausing before every individual tool call means the human can stop, inspect the trace, and abort between any two steps. | A single approval gate is simpler to implement, but a "production-grade" agent handling real mutations (per the stated project philosophy) should never let one click trigger an unbounded chain of side effects. |

## 5. Deployment Topology (dev mode)
Three local processes: `ai-control-tower` (Next.js, port 3000), `backend` (FastAPI/Uvicorn, port 8000), and on-demand FastMCP subprocesses spawned per tool call — no separate MCP server process to manage or monitor.
