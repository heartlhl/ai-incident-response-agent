from __future__ import annotations

import re

from incident_agent.agents.base import Agent
from incident_agent.models import AgentResult, AnalysisState, TimelineEvent
from incident_agent.utils.text import clip
from incident_agent.utils.timeutils import sortable_time


CHAT_RE = re.compile(
    r"^\[(?P<timestamp>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)\]\s+(?P<speaker>[^:]+):\s+(?P<message>.*)$"
)


class TimelineAgent(Agent):
    name = "Timeline Agent"

    def run(self, state: AnalysisState) -> AgentResult:
        incident = state.case.incident
        for alert in incident.get("alerts", []):
            state.timeline.append(
                TimelineEvent(
                    timestamp=alert.get("timestamp", incident.get("detected_at", "")),
                    source="alert",
                    kind=alert.get("name", "alert"),
                    summary=alert.get("description", alert.get("name", "Alert fired")),
                    severity=alert.get("severity", "warning"),
                    evidence_ref="incident.json",
                )
            )

        if incident.get("started_at"):
            state.timeline.append(
                TimelineEvent(
                    timestamp=incident["started_at"],
                    source="incident",
                    kind="start",
                    summary="Incident start time reported",
                    severity="warning",
                    evidence_ref="incident.json",
                )
            )
        if incident.get("detected_at"):
            state.timeline.append(
                TimelineEvent(
                    timestamp=incident["detected_at"],
                    source="incident",
                    kind="detected",
                    summary="Incident detected",
                    severity="critical",
                    evidence_ref="incident.json",
                )
            )
        if incident.get("resolved_at"):
            state.timeline.append(
                TimelineEvent(
                    timestamp=incident["resolved_at"],
                    source="incident",
                    kind="resolved",
                    summary="Incident marked resolved",
                    severity="info",
                    evidence_ref="incident.json",
                )
            )

        chat_events = 0
        for line in state.case.chat.splitlines():
            match = CHAT_RE.match(line.strip())
            if not match:
                continue
            chat_events += 1
            state.timeline.append(
                TimelineEvent(
                    timestamp=match.group("timestamp"),
                    source="chat",
                    kind="operator-note",
                    summary=f"{match.group('speaker')}: {clip(match.group('message'), 130)}",
                    severity="info",
                    evidence_ref="chat.md",
                )
            )

        deduped = {}
        for event in state.timeline:
            key = (event.timestamp, event.source, event.kind, event.summary)
            deduped[key] = event
        state.timeline = sorted(deduped.values(), key=lambda item: sortable_time(item.timestamp))

        artifact = {
            "event_count": len(state.timeline),
            "chat_events": chat_events,
            "sources": sorted({event.source for event in state.timeline}),
        }
        state.artifacts["timeline"] = artifact

        return AgentResult(
            agent=self.name,
            summary=f"Built a unified timeline with {len(state.timeline)} events.",
            findings=[f"Timeline sources: {', '.join(artifact['sources'])}", f"Included {chat_events} chat notes"],
            artifacts=artifact,
            confidence=0.86 if state.timeline else 0.3,
        )

