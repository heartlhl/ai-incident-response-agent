# Architecture

## Pipeline

```mermaid
flowchart LR
  A["Incident JSON"] --> B["Evidence Collector"]
  L["logs/*.log"] --> B
  M["metrics/*.csv"] --> B
  T["traces/*.json"] --> B
  D["deployments.json"] --> B
  C["chat.md + runbook.md"] --> B
  B --> I["Intake Agent"]
  B --> LA["Log Agent"]
  B --> MA["Metric Agent"]
  B --> TA["Trace Agent"]
  B --> CA["Change Agent"]
  LA --> TL["Timeline Agent"]
  MA --> TL
  TA --> TL
  CA --> TL
  TL --> RCA["Root Cause Agent"]
  RCA --> RA["Risk Agent"]
  RA --> AP["Action Planner"]
  AP --> RP["Report Agent"]
```

## Agent Contract

Every agent returns an `AgentResult`:

- `agent`: agent name.
- `summary`: concise human-readable result.
- `findings`: important observations.
- `artifacts`: structured machine-readable output.
- `confidence`: local confidence score.

The orchestrator stores all intermediate artifacts in `AnalysisState`, making the final report auditable.

## Root-Cause Scoring Signals

The current offline scoring engine combines deterministic signals:

- Temporal proximity between deployment and incident start.
- Service ownership match.
- Risk keywords in changed files and release notes.
- Log signatures such as timeout, 5xx, pool exhaustion, auth exception, slow query.
- Metric anomalies relative to local baseline.
- Trace dependency concentration and failing span status.

This gives a stable local demo while leaving a clean extension point for an OpenAI-compatible provider.

