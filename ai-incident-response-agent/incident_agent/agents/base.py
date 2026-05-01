from __future__ import annotations

from abc import ABC, abstractmethod

from incident_agent.models import AgentResult, AnalysisState


class Agent(ABC):
    name = "Agent"

    @abstractmethod
    def run(self, state: AnalysisState) -> AgentResult:
        raise NotImplementedError

