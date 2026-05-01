from __future__ import annotations

from incident_agent.agents.base import Agent
from incident_agent.models import AgentResult, AnalysisState, TimelineEvent
from incident_agent.utils.scoring import clamp
from incident_agent.utils.text import keyword_hits
from incident_agent.utils.timeutils import fmt_minutes, minutes_between


RISKY_CHANGE_KEYWORDS = [
    "connection pool",
    "timeout",
    "retry",
    "cache",
    "auth",
    "permission",
    "rate limit",
    "circuit",
    "database",
    "query",
    "migration",
    "feature flag",
    "config",
    "refactor",
]


class ChangeCorrelationAgent(Agent):
    name = "Change Correlation Agent"

    def run(self, state: AnalysisState) -> AgentResult:
        incident = state.case.incident
        anchor = incident.get("started_at") or incident.get("detected_at")
        primary_service = incident.get("service", "")
        correlated = []

        for deploy in state.case.deployments:
            deployed_at = deploy.get("deployed_at") or deploy.get("timestamp")
            delta = minutes_between(deployed_at, anchor)
            text = " ".join(
                [
                    str(deploy.get("service", "")),
                    str(deploy.get("version", "")),
                    " ".join(deploy.get("changes", [])),
                    " ".join(deploy.get("files", [])),
                ]
            )
            keywords = keyword_hits(text, RISKY_CHANGE_KEYWORDS)
            service_match = str(deploy.get("service", "")).lower() == str(primary_service).lower()
            time_score = 0.0
            if delta is not None:
                time_score = clamp(1.0 - (delta / 180.0))
            keyword_score = clamp(len(keywords) / 5.0)
            service_score = 1.0 if service_match else 0.35 if primary_service.lower() in text.lower() else 0.0
            risk_score = clamp(time_score * 0.45 + keyword_score * 0.35 + service_score * 0.2)
            if risk_score >= 0.2:
                item = {
                    "service": deploy.get("service", "unknown"),
                    "version": deploy.get("version", "unknown"),
                    "deployed_at": deployed_at,
                    "author": deploy.get("author", "unknown"),
                    "delta_from_start": fmt_minutes(delta),
                    "risk_score": round(risk_score, 3),
                    "keywords": keywords,
                    "changes": deploy.get("changes", []),
                    "files": deploy.get("files", []),
                }
                correlated.append(item)
                state.timeline.append(
                    TimelineEvent(
                        timestamp=deployed_at or "",
                        source="deployments",
                        kind="deployment",
                        summary=f"{item['service']} {item['version']} by {item['author']} ({item['delta_from_start']} from start)",
                        severity="warning" if risk_score >= 0.55 else "info",
                        evidence_ref="deployments.json",
                    )
                )

        correlated.sort(key=lambda item: item["risk_score"], reverse=True)
        artifact = {
            "anchor_time": anchor,
            "correlated_changes": correlated,
        }
        state.artifacts["change_correlation"] = artifact

        findings = [f"Evaluated {len(state.case.deployments)} deployment events"]
        if correlated:
            findings.append(f"Top correlated change: {correlated[0]['service']} {correlated[0]['version']}")
        else:
            findings.append("No deployment had strong temporal or semantic correlation")

        return AgentResult(
            agent=self.name,
            summary=f"Found {len(correlated)} changes that may be related to the incident.",
            findings=findings,
            artifacts=artifact,
            confidence=0.75 if correlated else 0.45,
        )

