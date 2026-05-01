# AI Incident Response Agent

An offline-first multi-agent command center for incident triage, emergency response, and postmortem generation.

The project intentionally runs with the Python standard library only. It includes:

- Multi-agent analysis pipeline: intake, evidence collection, log triage, metric anomaly detection, trace analysis, change correlation, timeline generation, root-cause ranking, risk assessment, action planning, and report generation.
- Web command center with incident selector, timeline, ranked hypotheses, evidence, action plan, and downloadable reports.
- CLI for batch analysis and report export.
- Two complete sample incidents.
- Optional OpenAI-compatible LLM adapter that can be wired in later, while the default heuristic engine works offline.

## Quick Start

```powershell
cd ai-incident-response-agent
python -m incident_agent list
python -m incident_agent analyze data/sample_incidents/payment_timeout --out reports/payment_timeout
python -m incident_agent serve --port 8765
```

Open:

```text
http://127.0.0.1:8765
```

## CLI

List bundled incidents:

```powershell
python -m incident_agent list
```

Analyze a case directory and export JSON, Markdown, and HTML:

```powershell
python -m incident_agent analyze data/sample_incidents/payment_timeout --out reports/payment_timeout
```

Create a blank incident case from a template:

```powershell
python -m incident_agent new-case my_real_incident --out data/local_incidents
```

Run the web command center:

```powershell
python -m incident_agent serve --host 127.0.0.1 --port 8765
```

## Incident Case Format

Each case is a folder with this shape:

```text
incident.json
deployments.json
runbook.md
chat.md
topology.json
logs/*.log
metrics/*.csv
traces/*.json
```

The system is deliberately connector-oriented. You can replace the filesystem connector with API connectors for Prometheus, Loki, Datadog, GitHub, Slack, PagerDuty, or Jira without rewriting the agent pipeline.

## Architecture

```mermaid
flowchart LR
  A["Incident case"] --> B["Evidence Collector"]
  B --> C["Log Agent"]
  B --> D["Metric Agent"]
  B --> E["Trace Agent"]
  B --> F["Change Agent"]
  C --> G["Timeline Agent"]
  D --> G
  E --> G
  F --> G
  G --> H["Root Cause Agent"]
  H --> I["Risk Agent"]
  I --> J["Action Planner"]
  J --> K["Postmortem Report"]
```

## What Makes It Agentic

This is not just a dashboard. Each agent owns a bounded reasoning task and emits structured artifacts. The orchestrator then composes those artifacts into an auditable decision trail:

- Log Agent turns noisy logs into signatures and anomaly evidence.
- Metric Agent compares current values with a local baseline and flags broken SLO symptoms.
- Trace Agent finds slow operations and dependency failures.
- Change Agent scores deployments by time proximity, service ownership, and risky change keywords.
- Root Cause Agent ranks hypotheses with evidence references.
- Risk Agent proposes emergency actions with blast-radius notes and rollback risk.
- Report Agent creates an executive summary and a postmortem-ready report.

## Review And Submission Materials

Chinese submission-ready materials are included:

- [Project description](docs/submission-description.md)
- [Evidence upload guide](docs/evidence-upload-guide.md)
- [Architecture notes](docs/architecture.md)

## Optional LLM Adapter

The default engine is deterministic and safe to run offline. To experiment with an OpenAI-compatible endpoint, set:

```powershell
$env:INCIDENT_AGENT_LLM_PROVIDER="openai_compatible"
$env:INCIDENT_AGENT_LLM_BASE_URL="https://api.openai.com"
$env:INCIDENT_AGENT_LLM_MODEL="gpt-4.1-mini"
$env:OPENAI_API_KEY="..."
```

The current pipeline does not require this adapter. It is provided as a clean extension point.

## Tests

```powershell
python -m unittest discover -s tests
```

