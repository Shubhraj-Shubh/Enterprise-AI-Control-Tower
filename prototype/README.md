# AI Control Tower: local prototype

An agent that watches a supply-chain KPI, notices a breach, proposes three scored recovery
plans, stops for a human to approve one, then executes the plan one tool call at a time with
a second approval in front of every write. It runs offline on committed data.

It is a prototype. The ERP it reads is a JSON file I wrote, the shipments in it are made up,
and the approvals in the demo are a keystroke rather than a real operator. What is not
simulated: the agent graph, the two interrupt gates, the SQLite checkpointer, the MCP tool
server, the write guard, and every number the evaluation prints.


## Run it

```bash
cd prototype
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python demo.py
```

One command prints the whole story. `python demo.py --interactive` stops at each approval and
waits for you to press Enter. `python demo.py --pick C` approves plan C instead of the
recommended one. Each run resets `data/erp_state.json` from `data/erp_state.pristine.json`
and deletes the old checkpoint file, so it is repeatable.

No API key is needed. `python -m pytest tests -q` runs 15 tests in about 2 seconds.

## What you will see

1. The breach: `fill_rate = 0.78` against a warning line of `0.85`, from a stock upload that
   rejected 37 rows.
2. The live module state read through the tool server, and a classification: this is real
   stock, not a data error, because SKU-118 is 120 units short at Mumbai. The rejected rows
   are called out separately.
3. Three plans, scored:

   | id | plan | units | cost | fill rate after | score |
   | --- | --- | --- | --- | --- | --- |
   | A | Hub rebalance, road transfer Pune to Mumbai | 120 | 864 | 1.00 | 0.83 |
   | B | Expedite, air freight from Chennai | 60 | 2016 | 0.91 | 0.35 |
   | C | Substitute SKU-204 and re-time the inbound | 45 | 0 | 0.85 | 0.59 |

   The scores are `0.6 × normalised recovery + 0.4 × normalised cheapness`, computed from
   this incident's own numbers. The recommendation is whichever plan scores highest, so the
   ranking moves when the data does.
4. The freight rates the plans use, cited from `documents/03-freight-rate-card.md`.
5. A pause. The graph stops before `prepare_tool_calls` and LangGraph writes the state to
   `.checkpoints.db`. Nothing has been written to the ERP.
6. Approval of the plan, then a second gate: the plan becomes an ordered queue of three tool
   calls and none of them have run.
7. One tool call per approval, printed with its arguments and its result, until the queue is
   empty.
8. Verification: the metric is re-read and the incident closes as `RESOLVED`.
9. The retrieval evaluation over the five committed documents.

## Real and simulated

| Real | Simulated |
| --- | --- |
| LangGraph `StateGraph`, 6 nodes, 2 `interrupt_before` gates | The ERP data in `data/erp_state.json` |
| `SqliteSaver` checkpointing, resumed with `invoke(None, config)` | The three shipments and their weights |
| FastMCP server over stdio, a real process per tool call | The 37 rejected upload rows |
| `mutates` flags enforced in code before any write | The human at the approval gate (a keystroke) |
| BM25 + hashed-vector retrieval and the metrics computed from them | The 10-question golden set (written by me, checked against the documents) |

The evaluation is a retrieval evaluation, not a claim about answer accuracy: it measures
whether the right chunk of the committed documents comes back for a question, and it is
computed on every run from the 5 documents and 10 questions in this folder.

## What is in here

```
prototype/
├── demo.py                     one command, the whole story
├── breach.json                 the incident that starts it
├── golden_set.jsonl            10 labelled questions (9 answerable, 1 not)
├── requirements.txt
├── data/
│   ├── erp_state.json          the simulated ERP (written by the demo)
│   └── erp_state.pristine.json the same file, for the reset
├── documents/                  5 supply-chain documents, committed
├── mcp_servers/
│   └── db_tools_server.py      FastMCP server: 6 tools over the JSON state
├── tools/
│   ├── registry.py             every tool, with a mutates flag
│   └── client.py               MCP stdio client, one process per call
├── graph/
│   ├── state.py                the state that flows through the graph
│   ├── nodes.py                load, classify, plan, prepare, execute, verify
│   ├── planner.py              the three plans and their scores
│   └── build.py                the graph, the gates, the checkpointer
├── retrieval/
│   ├── corpus.py               loads the documents, two chunkers
│   ├── index.py                BM25, hashed vectors, hybrid RRF
│   ├── metrics.py              recall@k, precision@k, MRR
│   ├── golden.py               loads and validates the golden set
│   └── evaluate.py             the evaluation table
└── tests/                      15 tests
```

## Design notes

**Two gates, not one.** The plan gate is where a person chooses; the step gate is where a
person consents to each write. Both are `interrupt_before` on the compiled graph, so the
pause is the framework's, not a `time.sleep` or an `input()` inside a node. The state is on
disk between gates, which is why `invoke(None, config)` can continue in a new process.

**`mutates` is checked, not documented.** `tools/registry.py` marks each tool, and
`execute_step_node` refuses to run a mutating tool unless `approved` is set in the state.
`allowed_tools(names, readonly=True)` drops every mutating tool, so a read-only run cannot
write even if a plan asks it to. `tests/test_registry.py` and `tests/test_graph.py` cover
both.

**Deterministic by default.** The planner is arithmetic over the ERP state and the rate
card, so the same input gives the same three plans and the same scores. There is no model in
the loop, which means nothing to hallucinate and nothing to pay for. `graph/planner.py`
`narrate()` is the one place a model could write prose, and it is off unless a key is set.

**The documents are the rate source.** The plans use 1.8/kg road and 4.2/kg air with a 250 kg
minimum, which are the numbers in `documents/03-freight-rate-card.md`, and the demo prints
the retrieved chunks that carry them.

## Limits

- The ERP is a JSON file. Nothing here talks to SAP, and the incident is triggered by a file
  rather than a real alert.
- The classifier is two rules (is there a stock gap, were rows rejected), not a model. It is
  right about this incident because the incident is the one it was written for.
- The retrieval evaluation measures chunk retrieval against a golden set I wrote. It does not
  measure whether a generated answer is correct.
- The approval UI is a keystroke. A real deployment needs identity, an audit trail of who
  approved what, and a rollback path for each tool.
- The reranker from the work version is not in this cut: it needs a model download, and this folder runs offline with no model.


