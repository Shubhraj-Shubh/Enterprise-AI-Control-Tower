# SOP-114: KPI Breach and Incident Response

## Scope
This procedure covers any breach of a critical operational KPI in the supply chain, inventory,
logistics, procurement or warehouse modules. It applies to every shift supervisor and to the
on-call operations lead.

## Severity classes
A breach of fill rate below 0.85 is a Class 1 incident. A breach of on-time dispatch below 0.90
is Class 2. A cost per unit above the approved rate card is Class 3. Class 1 must be raised
within 30 minutes of detection and escalated to the regional operations head.

## Response sequence
1. Detect: the monitoring job compares the live metric against its threshold every minute.
2. Classify: decide whether the breach is a data correction or a physical action.
3. Plan: prepare three scored recovery scenarios with an estimated cost and a fill rate recovery.
4. Approve: an operator must approve each tool call. No step executes without an approval.
5. Verify: confirm the metric moved and close the incident with a resolution note.

## Record keeping
Every approved step is appended to the resolution log with the operator name, the timestamp and
the tool output. Incidents without a resolution note stay open and appear on the daily report.
