from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


JsonDict = Dict[str, Any]


@dataclass
class IncidentCase:
    case_id: str
    path: str
    incident: JsonDict
    logs: List[JsonDict] = field(default_factory=list)
    metrics: List[JsonDict] = field(default_factory=list)
    traces: List[JsonDict] = field(default_factory=list)
    deployments: List[JsonDict] = field(default_factory=list)
    chat: str = ""
    runbook: str = ""
    topology: JsonDict = field(default_factory=dict)


@dataclass
class AgentResult:
    agent: str
    summary: str
    findings: List[str] = field(default_factory=list)
    artifacts: JsonDict = field(default_factory=dict)
    confidence: float = 0.0

    def to_dict(self) -> JsonDict:
        return {
            "agent": self.agent,
            "summary": self.summary,
            "findings": self.findings,
            "artifacts": self.artifacts,
            "confidence": round(float(self.confidence), 3),
        }


@dataclass
class TimelineEvent:
    timestamp: str
    source: str
    kind: str
    summary: str
    severity: str = "info"
    evidence_ref: Optional[str] = None

    def to_dict(self) -> JsonDict:
        return {
            "timestamp": self.timestamp,
            "source": self.source,
            "kind": self.kind,
            "summary": self.summary,
            "severity": self.severity,
            "evidence_ref": self.evidence_ref,
        }


@dataclass
class Hypothesis:
    hypothesis_id: str
    title: str
    confidence: float
    primary_service: str
    evidence: List[str] = field(default_factory=list)
    why: str = ""
    suggested_validation: List[str] = field(default_factory=list)
    counter_evidence: List[str] = field(default_factory=list)

    def to_dict(self) -> JsonDict:
        return {
            "hypothesis_id": self.hypothesis_id,
            "title": self.title,
            "confidence": round(float(self.confidence), 3),
            "primary_service": self.primary_service,
            "evidence": self.evidence,
            "why": self.why,
            "suggested_validation": self.suggested_validation,
            "counter_evidence": self.counter_evidence,
        }


@dataclass
class ActionItem:
    action_id: str
    phase: str
    title: str
    owner: str
    priority: str
    command_or_check: str
    expected_effect: str
    risk: str
    rollback: str
    status: str = "proposed"

    def to_dict(self) -> JsonDict:
        return {
            "action_id": self.action_id,
            "phase": self.phase,
            "title": self.title,
            "owner": self.owner,
            "priority": self.priority,
            "command_or_check": self.command_or_check,
            "expected_effect": self.expected_effect,
            "risk": self.risk,
            "rollback": self.rollback,
            "status": self.status,
        }


@dataclass
class AnalysisState:
    case: IncidentCase
    agent_results: List[AgentResult] = field(default_factory=list)
    artifacts: JsonDict = field(default_factory=dict)
    timeline: List[TimelineEvent] = field(default_factory=list)
    hypotheses: List[Hypothesis] = field(default_factory=list)
    actions: List[ActionItem] = field(default_factory=list)


@dataclass
class AnalysisReport:
    case_id: str
    incident: JsonDict
    summary: str
    severity: str
    agent_results: List[AgentResult]
    timeline: List[TimelineEvent]
    hypotheses: List[Hypothesis]
    actions: List[ActionItem]
    artifacts: JsonDict

    def to_dict(self) -> JsonDict:
        return {
            "case_id": self.case_id,
            "incident": self.incident,
            "summary": self.summary,
            "severity": self.severity,
            "agent_results": [item.to_dict() for item in self.agent_results],
            "timeline": [item.to_dict() for item in self.timeline],
            "hypotheses": [item.to_dict() for item in self.hypotheses],
            "actions": [item.to_dict() for item in self.actions],
            "artifacts": self.artifacts,
        }

