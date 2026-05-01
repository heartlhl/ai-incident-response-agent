from __future__ import annotations

import html
import json
import re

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
    body = _markdown_to_html(markdown)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <style>
    :root {{ --ink: #1d232f; --muted: #657184; --line: #d9e0ea; --accent: #0f8b8d; --bg: #f3f5f8; }}
    body {{ font-family: Inter, Segoe UI, Arial, sans-serif; margin: 0; color: var(--ink); background: var(--bg); }}
    main {{ max-width: 1080px; margin: 0 auto; padding: 34px; background: #fff; min-height: 100vh; box-shadow: 0 20px 70px rgba(30, 41, 59, 0.08); }}
    h1 {{ margin: 0 0 18px; font-size: 30px; line-height: 1.2; }}
    h2 {{ margin: 30px 0 12px; padding-top: 16px; border-top: 1px solid var(--line); font-size: 20px; }}
    h3 {{ margin: 22px 0 8px; font-size: 17px; color: #103f5c; }}
    p {{ line-height: 1.65; margin: 10px 0; }}
    ul {{ margin: 8px 0 14px; padding-left: 22px; line-height: 1.6; }}
    li {{ margin: 4px 0; }}
    strong {{ color: #0f5e66; }}
    pre {{ white-space: pre-wrap; overflow: auto; background: #111827; color: #e5e7eb; padding: 16px; border-radius: 8px; line-height: 1.55; }}
    .report {{ border-left: 5px solid var(--accent); padding-left: 22px; }}
  </style>
</head>
<body><main><article class="report">{body}</article></main></body>
</html>"""


def _markdown_to_html(markdown: str) -> str:
    lines = markdown.splitlines()
    out: list[str] = []
    in_list = False
    in_code = False
    code_lines: list[str] = []

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    for raw_line in lines:
        line = raw_line.rstrip()
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_code:
                out.append("<pre><code>" + html.escape("\n".join(code_lines)) + "</code></pre>")
                code_lines = []
                in_code = False
            else:
                close_list()
                in_code = True
            continue
        if in_code:
            code_lines.append(line)
            continue
        if not stripped:
            close_list()
            continue
        if stripped.startswith("### "):
            close_list()
            out.append(f"<h3>{_inline(stripped[4:])}</h3>")
        elif stripped.startswith("## "):
            close_list()
            out.append(f"<h2>{_inline(stripped[3:])}</h2>")
        elif stripped.startswith("# "):
            close_list()
            out.append(f"<h1>{_inline(stripped[2:])}</h1>")
        elif stripped.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{_inline(stripped[2:])}</li>")
        else:
            close_list()
            out.append(f"<p>{_inline(stripped)}</p>")
    close_list()
    if in_code:
        out.append("<pre><code>" + html.escape("\n".join(code_lines)) + "</code></pre>")
    return "\n".join(out)


def _inline(text: str) -> str:
    escaped = html.escape(text)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)

