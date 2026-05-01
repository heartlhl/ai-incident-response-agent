from __future__ import annotations

from pathlib import Path

from incident_agent.agents.action_plan import ActionPlannerAgent
from incident_agent.agents.change_correlation import ChangeCorrelationAgent
from incident_agent.agents.evidence import EvidenceCollectorAgent
from incident_agent.agents.intake import IntakeAgent
from incident_agent.agents.log_triage import LogTriageAgent
from incident_agent.agents.metrics import MetricAnomalyAgent
from incident_agent.agents.report import ReportAgent, build_executive_summary
from incident_agent.agents.risk import RiskAssessmentAgent
from incident_agent.agents.root_cause import RootCauseAgent
from incident_agent.agents.timeline import TimelineAgent
from incident_agent.agents.traces import TraceAnalysisAgent
from incident_agent.connectors.filesystem import load_case
from incident_agent.models import AnalysisReport, AnalysisState


class IncidentOrchestrator:
    def __init__(self) -> None:
        self.agents = [
            IntakeAgent(),
            EvidenceCollectorAgent(),
            LogTriageAgent(),
            MetricAnomalyAgent(),
            TraceAnalysisAgent(),
            ChangeCorrelationAgent(),
            TimelineAgent(),
            RootCauseAgent(),
            RiskAssessmentAgent(),
            ActionPlannerAgent(),
            ReportAgent(),
        ]

    def analyze(self, case_path: str | Path) -> AnalysisReport:
        case = load_case(case_path)
        state = AnalysisState(case=case)
        for agent in self.agents:
            result = agent.run(state)
            state.agent_results.append(result)

        severity = state.artifacts.get("intake", {}).get("severity", case.incident.get("severity", "unknown"))
        return AnalysisReport(
            case_id=case.case_id,
            incident=case.incident,
            summary=build_executive_summary(state),
            severity=severity,
            agent_results=state.agent_results,
            timeline=state.timeline,
            hypotheses=state.hypotheses,
            actions=state.actions,
            artifacts=state.artifacts,
        )

