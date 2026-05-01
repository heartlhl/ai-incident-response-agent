from __future__ import annotations

from incident_agent.agents.base import Agent
from incident_agent.models import AgentResult, AnalysisState


class RiskAssessmentAgent(Agent):
    name = "Risk Assessment Agent"

    def run(self, state: AnalysisState) -> AgentResult:
        top = state.hypotheses[0] if state.hypotheses else None
        severity = state.artifacts.get("intake", {}).get("severity", "UNKNOWN")
        risk_matrix = []

        risk_matrix.append(
            {
                "action": "rollback_recent_deployment",
                "risk": "medium",
                "benefit": "high" if top and top.hypothesis_id in {"HYP-DEPLOY-REGRESSION", "HYP-DB-POOL"} else "medium",
                "preconditions": ["Identify exact version", "Confirm database migrations are backward compatible"],
                "blast_radius": "service-level",
            }
        )
        risk_matrix.append(
            {
                "action": "scale_out_or_raise_pool",
                "risk": "medium",
                "benefit": "high" if top and top.hypothesis_id in {"HYP-DB-POOL", "HYP-CAPACITY"} else "low",
                "preconditions": ["Check DB max_connections", "Confirm autoscaling quota and replica health"],
                "blast_radius": "service and database",
            }
        )
        risk_matrix.append(
            {
                "action": "enable_circuit_breaker_or_fallback",
                "risk": "low",
                "benefit": "high" if top and top.hypothesis_id == "HYP-DEPENDENCY-TIMEOUT" else "medium",
                "preconditions": ["Fallback must be business-approved", "Monitor degraded-mode conversion impact"],
                "blast_radius": "affected endpoint",
            }
        )
        risk_matrix.append(
            {
                "action": "rate_limit_noncritical_traffic",
                "risk": "low",
                "benefit": "medium" if severity in {"SEV0", "SEV1", "SEV2"} else "low",
                "preconditions": ["Classify critical routes", "Notify customer-facing teams"],
                "blast_radius": "noncritical users or batch jobs",
            }
        )

        state.artifacts["risk_assessment"] = {
            "risk_matrix": risk_matrix,
            "decision_rule": "prefer reversible actions with high benefit and bounded blast radius",
        }
        findings = [f"{item['action']}: benefit={item['benefit']}, risk={item['risk']}" for item in risk_matrix[:3]]
        return AgentResult(
            agent=self.name,
            summary="Emergency options assessed for benefit, reversibility, and blast radius.",
            findings=findings,
            artifacts=state.artifacts["risk_assessment"],
            confidence=0.76,
        )

