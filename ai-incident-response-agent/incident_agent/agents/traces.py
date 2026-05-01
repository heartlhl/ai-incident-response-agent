from __future__ import annotations

from collections import Counter, defaultdict

from incident_agent.agents.base import Agent
from incident_agent.models import AgentResult, AnalysisState, TimelineEvent


class TraceAnalysisAgent(Agent):
    name = "Trace Analysis Agent"

    def run(self, state: AnalysisState) -> AgentResult:
        slow_spans = []
        error_spans = []
        dependency_counter = Counter()
        operation_durations = defaultdict(list)

        for span in state.case.traces:
            duration = _to_float(span.get("duration_ms")) or 0.0
            status = str(span.get("status", "ok")).lower()
            service = span.get("service", "unknown")
            operation = span.get("operation", "unknown")
            dependency = span.get("dependency") or span.get("peer_service") or "internal"
            operation_durations[(service, operation)].append(duration)
            if duration >= 1000:
                slow_spans.append(span)
                dependency_counter[dependency] += 1
            if status in {"error", "timeout", "5xx"} or int(span.get("status_code", 200) or 200) >= 500:
                error_spans.append(span)
                dependency_counter[dependency] += 1

        slow_examples = sorted(slow_spans, key=lambda item: _to_float(item.get("duration_ms")) or 0, reverse=True)[:8]
        error_examples = error_spans[:8]

        for span in slow_examples[:5] + error_examples[:5]:
            severity = "critical" if str(span.get("status", "")).lower() in {"error", "timeout", "5xx"} else "warning"
            state.timeline.append(
                TimelineEvent(
                    timestamp=span.get("timestamp", ""),
                    source="traces",
                    kind=str(span.get("status", "slow")),
                    summary=f"{span.get('service', 'unknown')} {span.get('operation', 'unknown')} -> {span.get('dependency', 'internal')} took {span.get('duration_ms')}ms",
                    severity=severity,
                    evidence_ref=f"{span.get('file')}#{span.get('index')}",
                )
            )

        operation_summary = []
        for (service, operation), durations in operation_durations.items():
            durations.sort()
            p95 = durations[int((len(durations) - 1) * 0.95)]
            operation_summary.append(
                {
                    "service": service,
                    "operation": operation,
                    "count": len(durations),
                    "p95_ms": round(p95, 1),
                    "max_ms": round(max(durations), 1),
                }
            )
        operation_summary.sort(key=lambda item: item["p95_ms"], reverse=True)

        artifact = {
            "span_count": len(state.case.traces),
            "slow_span_count": len(slow_spans),
            "error_span_count": len(error_spans),
            "top_dependencies": [{"dependency": key, "count": value} for key, value in dependency_counter.most_common(8)],
            "slow_examples": [_span_view(span) for span in slow_examples],
            "error_examples": [_span_view(span) for span in error_examples],
            "operation_summary": operation_summary[:10],
        }
        state.artifacts["trace_analysis"] = artifact

        findings = [f"Analyzed {len(state.case.traces)} trace spans"]
        if dependency_counter:
            findings.append(f"Most suspicious dependency: {dependency_counter.most_common(1)[0][0]}")
        if error_spans:
            findings.append(f"Found {len(error_spans)} failing spans")

        confidence = min(0.92, 0.45 + len(slow_spans) * 0.03 + len(error_spans) * 0.05)
        return AgentResult(
            agent=self.name,
            summary=f"Trace analysis found {len(slow_spans)} slow spans and {len(error_spans)} failing spans.",
            findings=findings,
            artifacts=artifact,
            confidence=confidence,
        )


def _to_float(value: object) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _span_view(span: dict) -> dict:
    return {
        "timestamp": span.get("timestamp"),
        "trace_id": span.get("trace_id"),
        "service": span.get("service"),
        "operation": span.get("operation"),
        "dependency": span.get("dependency"),
        "duration_ms": span.get("duration_ms"),
        "status": span.get("status"),
        "status_code": span.get("status_code"),
        "evidence_ref": f"{span.get('file')}#{span.get('index')}",
    }

