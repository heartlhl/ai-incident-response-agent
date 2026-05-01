from __future__ import annotations

from incident_agent.agents.base import Agent
from incident_agent.models import AgentResult, AnalysisState


class IntakeAgent(Agent):
    name = "Intake Agent"

    def run(self, state: AnalysisState) -> AgentResult:
        incident = state.case.incident
        severity = str(incident.get("severity", "unknown")).upper()
        service = incident.get("service", "unknown")
        symptoms = incident.get("symptoms", [])
        impacted_kpis = incident.get("impacted_kpis", [])

        blast_radius = "localized"
        if any("payment" in str(item).lower() or "checkout" in str(item).lower() for item in impacted_kpis + symptoms):
            blast_radius = "revenue-impacting"
        if severity in {"SEV0", "SEV1"}:
            blast_radius = "critical"

        state.artifacts["intake"] = {
            "severity": severity,
            "service": service,
            "blast_radius": blast_radius,
            "symptom_count": len(symptoms),
            "kpi_count": len(impacted_kpis),
            "started_at": incident.get("started_at"),
            "detected_at": incident.get("detected_at"),
            "resolved_at": incident.get("resolved_at"),
        }

        findings = [
            f"Primary service: {service}",
            f"Severity classified as {severity}",
            f"Blast radius estimated as {blast_radius}",
        ]
        if symptoms:
            findings.append("User-visible symptoms are present")
        if impacted_kpis:
            findings.append("Business KPIs are impacted")

        return AgentResult(
            agent=self.name,
            summary=f"{severity} incident on {service}; estimated blast radius: {blast_radius}.",
            findings=findings,
            artifacts=state.artifacts["intake"],
            confidence=0.82,
        )

