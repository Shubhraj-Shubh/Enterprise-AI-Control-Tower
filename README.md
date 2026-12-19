# Enterprise AI Control Tower

[![Architecture: LangGraph HITL](https://img.shields.io/badge/Architecture-LangGraph%20HITL-blue.svg)](https://langchain-ai.github.io/langgraph/)
[![Tools: FastMCP stdio](https://img.shields.io/badge/Tools-FastMCP%20stdio-cyan.svg)](https://gofastmcp.com)
[![Frontend: Next.js 15](https://img.shields.io/badge/Frontend-Next.js%2015-black.svg)](https://nextjs.org/)
[![Backend: FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)

An interactive enterprise digital-twin control tower designed for real-time supply-chain operations across 5 mission-critical modules: **Supply Chain**, **Inventory Management**, **Logistics**, **Procurement**, and **Warehouse Operations**.

The system pairs continuous live KPI simulation with a **production-grade LangGraph agent** enforcing strict **Human-In-The-Loop (HITL)** approval gates, dynamic manual override fallback, and decoupled **FastMCP** tool execution.

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    subgraph UI ["Frontend (Next.js 15 App Router)"]
        Gateway["Gateway Hub (app/page.tsx)"]
        ModuleDash["Module Dashboards (5 Supply-Chain Domains)"]
        HITL_UI["Step-by-Step HITL Approval & Trace UI"]
        Override_UI["Dynamic Manual Override (DataType-Aware)"]
        Chat_UI["Read-Only Assistant Widget"]
    end

    subgraph Proxy ["Next.js API Layer"]
        API_Tick["/api/tick (1s Simulation Tick)"]
        API_Agent["/api/agent/resolve (Agent Proxy)"]
        API_Chat["/api/chat (Chatbot Proxy)"]
        API_Reset["/api/reset (Database Reset)"]
    end

    subgraph Backend ["AI Core Backend (FastAPI + LangGraph)"]
        FastAPI_App["main.py (FastAPI App with CORS)"]
        StateDB[("checkpoints.db (SQLiteSaver)")]
        
        subgraph Graph ["LangGraph Execution Pipeline"]
            LoadContext["1. load_context"]
            Classify["2. classify (DATA_CORRECTION vs PHYSICAL_ACTION)"]
            Plan["3. plan (Propose 3 Scored Scenarios)"]
            Pause_Plan{{"⏸ HITL Gate: interrupt_before ['prepare_tool_calls']"}}
            PrepTools["4. prepare_tool_calls (Build Step Queue)"]
            Pause_Step{{"⏸ HITL Gate: interrupt_before ['execute_step']"}}
            ExecStep["5. execute_step (Run EXACTLY 1 Tool per Approval)"]
            Verify["6. verify (RESOLVED vs AWAITING_VERIFICATION)"]
        end
    end

    subgraph FastMCP_Subprocesses ["FastMCP Tool Servers (stdio Transport)"]
        Registry["mcp-servers/registry.py"]
        DB_Server["db_tools_server.py (DB Mutations & Audit Log)"]
        Search_Server["web_search_server.py (External News / Tavily)"]
        Carrier_Server["carrier_tracking_server.py (TMS Dispatch & ETA)"]
        Currency_Server["currency_server.py (FX Rates & Conversion)"]
        Vendor_Server["vendor_comms_server.py (Vendor Notification)"]
    end

    subgraph DataStore ["Simulation Data Layer (Flat JSON)"]
        MasterJSON["database/master/*.master.json (Golden Baseline)"]
        LiveJSON["database/live/*.live.json (Active Real-Time State)"]
        AuditLog["database/live/resolved-log.live.json (Append-Only Log)"]
        ContextJSON["context/*.context.json (SOPs & Reasoning Rules)"]
    end

    %% Wiring
    ModuleDash --> API_Tick
    HITL_UI --> API_Agent
    Chat_UI --> API_Chat
    Gateway --> API_Reset

    API_Tick <--> LiveJSON
    API_Reset --> MasterJSON --> LiveJSON
    
    API_Agent <--> FastAPI_App
    API_Chat <--> FastAPI_App
    FastAPI_App <--> Graph
    Graph <--> StateDB
    Graph <--> ContextJSON
    Graph <--> LiveJSON
    
    ExecStep --> Registry --> FastMCP_Subprocesses
    DB_Server <--> LiveJSON
    DB_Server --> AuditLog
```

---

## 🚀 Quickstart & Setup Guide

### 1. Prerequisites
- **Python 3.10+** (Tested on Python 3.12 & 3.14)
- **Node.js 18+** & **npm**
- **Google Gemini API Key** (or Google AI Studio key)

---

### 2. Backend Setup (FastAPI + LangGraph)

```bash
# Navigate to the backend directory
cd backend

# Install dependencies
pip install -r requirements.txt
```

#### Configure Environment Variables
Create a `.env` file in `backend/`:

```env
# backend/.env
GEMINI_API_KEY="your_gemini_api_key_here"

# Optional: LangSmith Observability & Tracing
LANGCHAIN_TRACING_V2="true"
LANGCHAIN_API_KEY="your_langchain_key_here"
LANGCHAIN_PROJECT="Enterprise AI Control Tower"
```

#### Start the Backend Server

> **Note on Windows PowerShell / CMD:**  
> If `uvicorn` is not recognized as a command (because Python's Scripts folder is not on your Windows PATH), always launch uvicorn using Python's module flag `-m`:

```bash
python -m uvicorn main:app --reload --port 8000
```

The FastAPI backend will start on **http://127.0.0.1:8000** with OpenAPI documentation available at **http://127.0.0.1:8000/docs**.

---

### 3. MCP Tool Servers Setup

The FastMCP tool servers (`mcp-servers/*.py`) run as decoupled `stdio` subprocesses spawned on demand by `backend/core/helpers.py`.

```bash
# In another terminal, install tool server dependencies
cd mcp-servers
pip install -r requirements.txt
```

*You do not need to run a background daemon for MCP servers—the backend spawns and initializes them on demand.*

---

### 4. Frontend Setup (Next.js 15)

```bash
# Navigate to the frontend directory
cd ai-control-tower

# Install dependencies
npm install

# Start the development server
npm run dev
```

Open your browser and navigate to **http://localhost:3000**.

---

## 🎯 Key Capabilities & Architectural Highlights

### 1. The Middle Path: Human-In-The-Loop (HITL) Safety
- **No Black Boxes**: Fully autonomous agents risk unvetted database mutations and operational chaos. 
- **The Solution**: The LangGraph agent drafts an intelligent multi-step resolution plan with 3 scored scenarios, then physically halts at `interrupt_before=["prepare_tool_calls", "execute_step"]`.
- **Granular Approvals**: The human operator reviews each tool name, precise input payload, and raw output before authorizing the next step (`Approve Next Step: <toolName>`).

### 2. Multi-Scenario Decision Optimization
- Formulates **3 distinct scored candidate strategies** on demand:
  1. *Scenario 1 (Recommended)*: Hub Rebalance & Lateral Transfers (Incentive-safe, optimal ROI).
  2. *Scenario 2*: Expedited Freight / Priority Transport.
  3. *Scenario 3*: Compliant SKU Substitution / Inbound Re-timing.
- Quantifies projected **Line Fill Rate Recovery %**, **Estimated Net Cost $**, and **Exposure Avoided $** for executive trade-off evaluation.

### 3. The BAmF Framework (Maker-Input-Checker)
- **Maker**: Gemini LLM analyzes breached conditions and proposes structured resolution steps.
- **Input Gate**: Pydantic models strictly validate all state transitions and API request contracts.
- **Checker / Auto-Injection**: `_build_clean_args()` sanitizes parameters, prevents hallucinated arguments, and enforces data types before invoking FastMCP tools.

### 4. Physical vs. Data Verification Lifecycle
- **Data Corrections** (e.g., re-tuning min/max levels, updating metrics) resolve automatically upon tool execution (`RESOLVED`).
- **Physical Actions** (e.g., carrier dispatches, vendor escalations) transition to `AWAITING_VERIFICATION`. The issue remains flagged until an operator physically confirms completion in the warehouse or yard.

### 5. Dynamic Manual Override
- Every KPI tile includes a context-aware manual fallback.
- The input UI dynamically adapts based on the metric's `dataType` (`number`, `boolean`, `string`), allowing operators to instantly restore normal operations without relying on the AI.

### 6. Strict Read-Only Chatbot Isolation
- The floating **Operations Twin AI** assistant answers questions grounded in live module context.
- Hard-coded defense-in-depth ensures the chatbot only has access to read-only tools (`mutates: False`), completely isolating conversational AI from data mutation pathways.

---

## 📁 Repository Structure

```text
Enterprise-AI-Control-Tower/
├── ai-control-tower/          # Next.js 15 App Router Frontend
│   ├── app/                   # 5 Domain Dashboards + Gateway + API routes
│   │   ├── api/               # API routes (tick, agent, chat, reset, manual-resolve, verify)
│   │   ├── components/        # Unified ModuleDashboardView component & UI system
│   │   ├── supply-chain/      # Supplier delay & disruption monitoring
│   │   ├── inventory/         # Line fill rate & stockout risk dashboard
│   │   ├── logistics/         # Carrier capacity & OTD monitoring
│   │   ├── procurement/       # Vendor confirmation & PO backlog
│   │   └── warehouse-ops/     # Pick accuracy & dock-to-stock tracking
│   └── package.json           # Frontend dependencies
├── backend/                   # FastAPI + LangGraph AI Core
│   ├── core/                  # Configuration, LLM initialization, MCPClient
│   ├── graphs/                # LangGraph StateGraph, nodes, and Pydantic schemas
│   ├── routers/               # FastAPI endpoints (/agent/propose, /agent/execute, /chatbot/ask)
│   ├── checkpoints.db         # SQLite persistent state checkpointer
│   ├── main.py                # FastAPI entry point with CORS middleware
│   └── requirements.txt       # Python dependencies
├── mcp-servers/               # Decoupled FastMCP Tool Servers
│   ├── registry.py            # Central tool metadata and transport registry
│   ├── db_tools_server.py     # Database read/write & audit logging tools
│   ├── web_search_server.py   # External intelligence lookup (Tavily/Simulated)
│   ├── carrier_tracking_server.py # Carrier dispatch & tracking tools
│   ├── currency_server.py     # Real-time FX conversion tools
│   └── vendor_comms_server.py # Vendor notification dispatch tools
├── context/                   # Per-Module SOPs, reasoning rules, and allowed tools
│   ├── inventory.context.json
│   ├── logistics.context.json
│   ├── procurement.context.json
│   ├── supply-chain.context.json
│   └── warehouse-ops.context.json
├── database/
│   ├── master/                # Golden baseline data (pre-seeded with demo issues)
│   └── live/                  # Mutable real-time working copy updated every tick
├── ARCHITECTURE_TRANSPARENCY_AND_GLOSSARY.md # Technical specification & domain glossary
└── documents/                 # Architecture specifications (SRS, HLD, LLD)
```

---

## 🧪 Demonstration & Testing Walkthrough

1. **Simulation Tick**: Open any dashboard (e.g., `/supply-chain`). The page polls `/api/tick` every second, simulating realistic KPI drift and asymptotic trends.
2. **Issue Breach**: When a metric crosses its critical threshold, an active alert card appears with full breach diagnostics.
3. **Agent Proposal**: Click **✨ Propose Resolution Scenarios**. LangGraph executes `load_context` → `classify` → `plan` and displays 3 scored resolution scenarios with estimated ROI without mutating state.
4. **Step-by-Step Approval**: Select a scenario and click **Approve & Stage Scenario (HITL)**. Review the first tool payload in the inline execution trace, then click **Approve Next Step: <toolName>** for each subsequent step.
5. **Physical Verification**: For physical action steps (like carrier dispatch), review the `AWAITING_VERIFICATION` status and click **Confirm Verified** to officially close the issue.
6. **Audit Trail**: Scroll to the **Resolution History** table to see the timestamped record documenting before/after metric values and resolution mode.
7. **Reset Simulation**: Return to the Gateway (`/`) and click **⟳ Reset Simulation** to restore all live JSON files to their seeded master baseline.

---

## 📄 License & Attribution
Developed at **TCG Digital (Kolkata)** by **Shubhraj Singh Dodiya (IIT Kharagpur)**.

## Local prototype

`prototype/` is a runnable version of the pipeline: a KPI breach, three scored recovery plans, a human approval gate, one tool call per approval, and a retrieval evaluation over five committed documents. No API key needed.


---
*Verified production build & architecture documentation updated as of September 2026.*
