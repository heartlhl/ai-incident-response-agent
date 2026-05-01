from __future__ import annotations

from collections import defaultdict
from statistics import median
from typing import Dict, List

from incident_agent.agents.base import Agent
from incident_agent.models import AgentResult, AnalysisState, TimelineEvent


class MetricAnomalyAgent(Agent):
    name = "Metric Anomaly Agent"

    def run(self, state: AnalysisState) -> AgentResult:
        grouped: Dict[tuple[str, str], List[dict]] = defaultdict(list)
        for row in state.case.metrics:
            metric = row.get("metric", "unknown")
            service = row.get("service", state.case.incident.get("service", "unknown"))
            grouped[(service, metric)].append(row)

        anomalies = []
        events = []
        for (service, metric), rows in grouped.items():
            sorted_rows = sorted(rows, key=lambda item: item.get("timestamp", ""))
            values = [_to_float(row.get("value")) for row in sorted_rows]
            values = [value for value in values if value is not None]
            if len(values) < 3:
                continue
            baseline_values = values[: max(2, min(5, len(values) // 2))]
            baseline = median(baseline_values)
            peak = max(values)
            latest = values[-1]
            multiplier = peak / baseline if baseline else 0
            absolute_delta = peak - baseline
            is_anomaly = multiplier >= 1.5 or _metric_threshold_hit(metric, peak, latest)
            if is_anomaly:
                peak_row = max(sorted_rows, key=lambda row: _to_float(row.get("value")) or 0)
                anomaly = {
                    "service": service,
                    "metric": metric,
                    "baseline": round(baseline, 3),
                    "peak": round(peak, 3),
                    "latest": round(latest, 3),
                    "multiplier": round(multiplier, 2),
                    "absolute_delta": round(absolute_delta, 3),
                    "timestamp": peak_row.get("timestamp"),
                    "evidence_ref": f"{peak_row.get('file')}:{peak_row.get('row')}",
                }
                anomalies.append(anomaly)
                events.append(
                    TimelineEvent(
                        timestamp=peak_row.get("timestamp", ""),
                        source="metrics",
                        kind="anomaly",
                        summary=f"{service}.{metric} peaked at {anomaly['peak']} ({anomaly['multiplier']}x baseline)",
                        severity="critical" if multiplier >= 3 else "warning",
                        evidence_ref=anomaly["evidence_ref"],
                    )
                )

        anomalies.sort(key=lambda item: (item["multiplier"], item["absolute_delta"]), reverse=True)
        artifact = {
            "series_count": len(grouped),
            "anomalies": anomalies[:12],
        }
        state.artifacts["metric_anomalies"] = artifact
        state.timeline.extend(events)

        findings = [f"Analyzed {len(grouped)} metric series"]
        if anomalies:
            findings.append(f"Top anomaly: {anomalies[0]['service']}.{anomalies[0]['metric']}")
        else:
            findings.append("No metric series crossed anomaly thresholds")

        confidence = 0.78 if anomalies else 0.48
        return AgentResult(
            agent=self.name,
            summary=f"Detected {len(anomalies)} metric anomalies.",
            findings=findings,
            artifacts=artifact,
            confidence=confidence,
        )


def _to_float(value: object) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _metric_threshold_hit(metric: str, peak: float, latest: float) -> bool:
    name = metric.lower()
    if "error" in name and peak >= 2:
        return True
    if "latency" in name and peak >= 1000:
        return True
    if "pool" in name and peak >= 85:
        return True
    if "cpu" in name and peak >= 85:
        return True
    return latest >= peak and peak > 0

