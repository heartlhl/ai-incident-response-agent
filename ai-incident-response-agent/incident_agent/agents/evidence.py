from __future__ import annotations

from incident_agent.agents.base import Agent
from incident_agent.models import AgentResult, AnalysisState


class EvidenceCollectorAgent(Agent):
    name = "Evidence Collector Agent"

    def run(self, state: AnalysisState) -> AgentResult:
        case = state.case
        log_files = sorted({item["file"] for item in case.logs})
        metric_files = sorted({item["file"] for item in case.metrics})
        trace_files = sorted({item["file"] for item in case.traces})

        artifact = {
            "log_lines": len(case.logs),
            "log_files": log_files,
            "metric_rows": len(case.metrics),
            "metric_files": metric_files,
            "trace_spans": len(case.traces),
            "trace_files": trace_files,
            "deployment_events": len(case.deployments),
            "has_chat": bool(case.chat.strip()),
            "has_runbook": bool(case.runbook.strip()),
            "has_topology": bool(case.topology),
        }
        state.artifacts["evidence_inventory"] = artifact

        findings = [
            f"Loaded {len(case.logs)} log lines from {len(log_files)} files",
            f"Loaded {len(case.metrics)} metric rows from {len(metric_files)} files",
            f"Loaded {len(case.traces)} trace spans from {len(trace_files)} files",
            f"Loaded {len(case.deployments)} deployment events",
        ]
        if not case.runbook:
            findings.append("No runbook found; recommended to add service-specific remediation steps")

        confidence = 0.9 if case.logs and case.metrics else 0.62
        return AgentResult(
            agent=self.name,
            summary="Evidence inventory completed.",
            findings=findings,
            artifacts=artifact,
            confidence=confidence,
        )

