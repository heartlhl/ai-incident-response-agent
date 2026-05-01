from __future__ import annotations

from collections import Counter, defaultdict

from incident_agent.agents.base import Agent
from incident_agent.models import AgentResult, AnalysisState, TimelineEvent
from incident_agent.utils.text import clip, keyword_hits, normalize_signature, parse_log_line


SEVERE_KEYWORDS = [
    "timeout",
    "timed out",
    "connection pool",
    "pool exhausted",
    "too many connections",
    "5xx",
    "500",
    "503",
    "exception",
    "error",
    "slow query",
    "deadlock",
    "oom",
    "out of memory",
    "circuit open",
    "rate limit",
]


class LogTriageAgent(Agent):
    name = "Log Triage Agent"

    def run(self, state: AnalysisState) -> AgentResult:
        parsed = []
        signatures = Counter()
        keyword_counter = Counter()
        service_counter = Counter()
        examples = {}
        events = []

        for item in state.case.logs:
            parsed_line = parse_log_line(item["text"])
            if not parsed_line:
                continue
            record = {**item, **parsed_line}
            parsed.append(record)
            service_counter[record["service"]] += 1
            hits = keyword_hits(record["message"], SEVERE_KEYWORDS)
            if record["level"] in {"WARN", "ERROR", "FATAL"} or hits:
                signature = normalize_signature(record["message"])
                signatures[signature] += 1
                examples.setdefault(signature, record)
                for hit in hits:
                    keyword_counter[hit] += 1
                events.append(
                    TimelineEvent(
                        timestamp=record["timestamp"],
                        source="logs",
                        kind=record["level"].lower(),
                        summary=f"{record['service']}: {clip(record['message'], 120)}",
                        severity="critical" if record["level"] in {"ERROR", "FATAL"} else "warning",
                        evidence_ref=f"{record['file']}:{record['line']}",
                    )
                )

        top_patterns = []
        for signature, count in signatures.most_common(8):
            example = examples[signature]
            top_patterns.append(
                {
                    "signature": signature,
                    "count": count,
                    "service": example["service"],
                    "level": example["level"],
                    "first_seen": example["timestamp"],
                    "example": clip(example["message"], 220),
                    "evidence_ref": f"{example['file']}:{example['line']}",
                }
            )

        artifact = {
            "parsed_lines": len(parsed),
            "top_patterns": top_patterns,
            "keyword_hits": [{"keyword": key, "count": value} for key, value in keyword_counter.most_common()],
            "service_log_volume": [{"service": key, "count": value} for key, value in service_counter.most_common()],
        }
        state.artifacts["log_triage"] = artifact
        state.timeline.extend(events)

        findings = [f"Found {len(top_patterns)} notable log signatures"]
        if top_patterns:
            findings.append(f"Most frequent pattern: {top_patterns[0]['signature']}")
        if keyword_counter:
            findings.append(f"Strongest keyword signal: {keyword_counter.most_common(1)[0][0]}")

        confidence = min(0.95, 0.45 + len(top_patterns) * 0.08 + len(keyword_counter) * 0.04)
        return AgentResult(
            agent=self.name,
            summary=f"Log triage found {sum(signatures.values())} anomalous log events.",
            findings=findings,
            artifacts=artifact,
            confidence=confidence,
        )

