from __future__ import annotations

import html
import json

from incident_agent.agents.base import Agent
from incident_agent.models import AgentResult, AnalysisState


class ReportAgent(Agent):
    name = "Report Agent"

    def run(self, state: AnalysisState) -> AgentResult:
        markdown = build_markdown_report(state)
        report_html = build_html_report(state, markdown)
        state.artifacts["report_markdown"] = markdown
        state.artifacts["report_html"] = report_html
        return AgentResult(
            agent=self.name,
            summary="Generated Markdown and HTML postmortem reports.",
            findings=["Report includes timeline, evidence, hypotheses, action plan, and open validation checks"],
            artifacts={"markdown_chars": len(markdown), "html_chars": len(report_html)},
            confidence=0.88,
        )


def build_markdown_report(state: AnalysisState) -> str:
    incident = state.case.incident
    title = incident.get("title", state.case.case_id)
    top = state.hypotheses[0] if state.hypotheses else None
    lines = [
        f"# Incident Report: {title}",
        "",
        "## Executive Summary",
        "",
        build_executive_summary(state),
        "",
        "## Incident Facts",
        "",
        f"- Case ID: {state.case.case_id}",
        f"- Severity: {incident.get('severity', 'unknown')}",
        f"- Primary service: {incident.get('service', 'unknown')}",
        f"- Started at: {incident.get('started_at', 'unknown')}",
        f"- Detected at: {incident.get('detected_at', 'unknown')}",
        f"- Resolved at: {incident.get('resolved_at') or 'not provided'}",
        "",
        "## Ranked Root-Cause Hypotheses",
        "",
    ]
    for index, hypothesis in enumerate(state.hypotheses, start=1):
        lines.extend(
            [
                f"### {index}. {hypothesis.title} ({hypothesis.confidence:.0%})",
                "",
                hypothesis.why,
                "",
                "**Evidence**",
                "",
            ]
        )
        for item in hypothesis.evidence or ["No direct evidence attached."]:
            lines.append(f"- {item}")
        lines.extend(["", "**Validation checks**", ""])
        for item in hypothesis.suggested_validation:
            lines.append(f"- {item}")
        lines.append("")
    if not top:
        lines.extend(["No strong hypotheses were produced.", ""])

    lines.extend(["## Timeline", ""])
    for event in state.timeline:
        ref = f" ({event.evidence_ref})" if event.evidence_ref else ""
        lines.append(f"- {event.timestamp} [{event.source}/{event.kind}] {event.summary}{ref}")

    lines.extend(["", "## Immediate Action Plan", ""])
    for action in state.actions:
        lines.extend(
            [
                f"### {action.action_id}: {action.title}",
                "",
                f"- Phase: {action.phase}",
                f"- Owner: {action.owner}",
                f"- Priority: {action.priority}",
                f"- Check: {action.command_or_check}",
                f"- Expected effect: {action.expected_effect}",
                f"- Risk: {action.risk}",
                f"- Rollback: {action.rollback}",
                "",
            ]
        )

    lines.extend(["## Evidence Inventory", ""])
    inventory = state.artifacts.get("evidence_inventory", {})
    for key, value in inventory.items():
        lines.append(f"- {key}: {value}")

    lines.extend(["", "## Machine-Readable Artifact Snapshot", ""])
    compact = {
        "hypotheses": [item.to_dict() for item in state.hypotheses],
        "actions": [item.to_dict() for item in state.actions],
        "risk_assessment": state.artifacts.get("risk_assessment", {}),
    }
    lines.extend(["```json", json.dumps(compact, indent=2, ensure_ascii=False), "```", ""])
    return "\n".join(lines)


def build_executive_summary(state: AnalysisState) -> str:
    incident = state.case.incident
    top = state.hypotheses[0] if state.hypotheses else None
    severity = incident.get("severity", "unknown")
    service = incident.get("service", "unknown")
    symptoms = incident.get("symptoms", [])
    symptom_text = "; ".join(symptoms[:2]) if symptoms else "symptoms were not specified"
    if top:
        return (
            f"{severity} incident affecting {service}. Observed impact: {symptom_text}. "
            f"The leading hypothesis is '{top.title}' with {top.confidence:.0%} confidence. "
            f"Recommended next move: execute containment and validate the top hypothesis before broad rollback."
        )
    return f"{severity} incident affecting {service}. Observed impact: {symptom_text}. Evidence is insufficient for a confident cause."


def build_html_report(state: AnalysisState, markdown: str) -> str:
    title = html.escape(state.case.incident.get("title", state.case.case_id))
    escaped = html.escape(markdown)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <style>
    body {{ font-family: Inter, Segoe UI, Arial, sans-serif; margin: 0; color: #19202a; background: #f5f7fb; }}
    main {{ max-width: 980px; margin: 0 auto; padding: 32px; background: #fff; min-height: 100vh; }}
    pre {{ white-space: pre-wrap; line-height: 1.55; font-size: 14px; }}
  </style>
</head>
<body><main><pre>{escaped}</pre></main></body>
</html>"""

