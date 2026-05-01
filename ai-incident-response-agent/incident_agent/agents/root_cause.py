from __future__ import annotations

from incident_agent.agents.base import Agent
from incident_agent.models import AgentResult, AnalysisState, Hypothesis
from incident_agent.utils.scoring import clamp


class RootCauseAgent(Agent):
    name = "Root Cause Agent"

    def run(self, state: AnalysisState) -> AgentResult:
        incident = state.case.incident
        service = incident.get("service", "unknown")
        artifacts = state.artifacts
        log_patterns = artifacts.get("log_triage", {}).get("top_patterns", [])
        log_text = " ".join(pattern.get("signature", "") + " " + pattern.get("example", "") for pattern in log_patterns).lower()
        keyword_hits = artifacts.get("log_triage", {}).get("keyword_hits", [])
        keyword_names = {item["keyword"] for item in keyword_hits}
        anomalies = artifacts.get("metric_anomalies", {}).get("anomalies", [])
        trace_deps = artifacts.get("trace_analysis", {}).get("top_dependencies", [])
        changes = artifacts.get("change_correlation", {}).get("correlated_changes", [])

        hypotheses = [
            self._db_pool_hypothesis(service, log_text, keyword_names, anomalies, changes),
            self._deploy_regression_hypothesis(service, changes, log_patterns, anomalies),
            self._dependency_timeout_hypothesis(service, keyword_names, trace_deps, log_patterns, anomalies),
            self._traffic_or_capacity_hypothesis(service, log_text, anomalies, trace_deps),
            self._cache_auth_hypothesis(service, log_text, keyword_names, changes, anomalies),
        ]
        hypotheses = [item for item in hypotheses if item.confidence >= 0.18]
        hypotheses.sort(key=lambda item: item.confidence, reverse=True)
        state.hypotheses = hypotheses[:5]
        state.artifacts["root_cause"] = {
            "ranked_hypotheses": [item.to_dict() for item in state.hypotheses],
            "method": "weighted evidence scoring over logs, metrics, traces, and recent changes",
        }

        findings = []
        if state.hypotheses:
            top = state.hypotheses[0]
            findings.append(f"Top hypothesis: {top.title} ({top.confidence:.0%})")
            findings.append(f"Primary service: {top.primary_service}")
        else:
            findings.append("Evidence was insufficient to rank a strong root-cause hypothesis")

        return AgentResult(
            agent=self.name,
            summary="Root-cause hypotheses ranked from cross-source evidence.",
            findings=findings,
            artifacts=state.artifacts["root_cause"],
            confidence=state.hypotheses[0].confidence if state.hypotheses else 0.25,
        )

    def _db_pool_hypothesis(self, service: str, log_text: str, keyword_names: set[str], anomalies: list[dict], changes: list[dict]) -> Hypothesis:
        pool_anomalies = [item for item in anomalies if "pool" in item["metric"].lower()]
        db_anomalies = [item for item in anomalies if "db" in item["metric"].lower() or "latency" in item["metric"].lower()]
        risky_changes = [item for item in changes if any("connection pool" in key or "database" in key for key in item.get("keywords", []))]
        score = 0.15
        score += 0.3 if "connection pool" in keyword_names or "pool exhausted" in log_text else 0
        score += 0.2 if pool_anomalies else 0
        score += 0.14 if db_anomalies else 0
        score += 0.16 if risky_changes else 0
        evidence = []
        if pool_anomalies:
            evidence.append(f"Pool metric anomaly: {pool_anomalies[0]['metric']} peaked at {pool_anomalies[0]['peak']}")
        if db_anomalies:
            evidence.append(f"DB/latency metric anomaly: {db_anomalies[0]['metric']} peaked at {db_anomalies[0]['peak']}")
        if risky_changes:
            evidence.append(f"Recent risky change: {risky_changes[0]['service']} {risky_changes[0]['version']}")
        if "pool exhausted" in log_text or "connection pool" in log_text:
            evidence.append("Logs contain connection-pool exhaustion signals")
        return Hypothesis(
            hypothesis_id="HYP-DB-POOL",
            title="Database connection pool exhaustion or misconfiguration",
            confidence=clamp(score),
            primary_service=service,
            evidence=evidence,
            why="The strongest combined signal links elevated latency/errors with pool-related logs and a nearby risky change.",
            suggested_validation=[
                "Compare current pool size, max active connections, wait time, and database max_connections.",
                "Check whether connection acquisition latency rose before application latency.",
                "Temporarily restore previous pool configuration in one canary instance.",
            ],
            counter_evidence=["If DB CPU, lock waits, and pool wait time remain normal, this hypothesis weakens."],
        )

    def _deploy_regression_hypothesis(self, service: str, changes: list[dict], log_patterns: list[dict], anomalies: list[dict]) -> Hypothesis:
        top_change = changes[0] if changes else None
        score = 0.12
        if top_change:
            score += top_change.get("risk_score", 0) * 0.48
        if log_patterns:
            score += 0.12
        if anomalies:
            score += 0.1
        evidence = []
        if top_change:
            evidence.append(f"Deployment {top_change['service']} {top_change['version']} occurred {top_change['delta_from_start']} from incident start")
            if top_change.get("keywords"):
                evidence.append(f"Risk keywords in change: {', '.join(top_change['keywords'][:4])}")
        if log_patterns:
            evidence.append(f"New notable log pattern: {log_patterns[0]['signature']}")
        return Hypothesis(
            hypothesis_id="HYP-DEPLOY-REGRESSION",
            title="Recent deployment introduced a behavioral regression",
            confidence=clamp(score),
            primary_service=top_change.get("service", service) if top_change else service,
            evidence=evidence,
            why="Temporal proximity plus risky change semantics make the deployment a plausible causal trigger.",
            suggested_validation=[
                "Diff the deployed version against the previous stable version.",
                "Run the failing path against the previous build in staging.",
                "Check whether rollback or disabling the related feature flag reduces errors.",
            ],
            counter_evidence=["If the same symptoms started before the change, deployment causality is unlikely."],
        )

    def _dependency_timeout_hypothesis(self, service: str, keyword_names: set[str], trace_deps: list[dict], log_patterns: list[dict], anomalies: list[dict]) -> Hypothesis:
        timeout_signal = "timeout" in keyword_names or "timed out" in keyword_names
        top_dep = trace_deps[0]["dependency"] if trace_deps else "unknown dependency"
        latency_anomalies = [item for item in anomalies if "latency" in item["metric"].lower()]
        score = 0.1 + (0.25 if timeout_signal else 0) + (0.2 if trace_deps else 0) + (0.15 if latency_anomalies else 0)
        evidence = []
        if timeout_signal:
            evidence.append("Logs contain timeout signals")
        if trace_deps:
            evidence.append(f"Traces repeatedly implicate dependency: {top_dep}")
        if latency_anomalies:
            evidence.append(f"Latency anomaly: {latency_anomalies[0]['metric']} peaked at {latency_anomalies[0]['peak']}")
        if log_patterns:
            evidence.append(f"Representative log pattern: {log_patterns[0]['example']}")
        return Hypothesis(
            hypothesis_id="HYP-DEPENDENCY-TIMEOUT",
            title="Downstream dependency latency or timeout cascade",
            confidence=clamp(score),
            primary_service=service,
            evidence=evidence,
            why="Timeout-heavy logs and trace dependency concentration indicate that the user-facing service may be waiting on a slow downstream component.",
            suggested_validation=[
                "Check downstream service health and error budget for the same window.",
                "Compare client-side timeout values with dependency p95/p99 latency.",
                "Enable circuit breaker or fallback for the dependency in a controlled rollout.",
            ],
            counter_evidence=["If traces show local processing time dominates, the downstream hypothesis weakens."],
        )

    def _traffic_or_capacity_hypothesis(self, service: str, log_text: str, anomalies: list[dict], trace_deps: list[dict]) -> Hypothesis:
        qps = [item for item in anomalies if "qps" in item["metric"].lower() or "traffic" in item["metric"].lower()]
        cpu = [item for item in anomalies if "cpu" in item["metric"].lower()]
        score = 0.08 + (0.22 if qps else 0) + (0.18 if cpu else 0) + (0.1 if "rate limit" in log_text else 0)
        evidence = []
        if qps:
            evidence.append(f"Traffic anomaly: {qps[0]['metric']} reached {qps[0]['peak']}")
        if cpu:
            evidence.append(f"Capacity anomaly: {cpu[0]['metric']} reached {cpu[0]['peak']}")
        if "rate limit" in log_text:
            evidence.append("Logs contain rate-limit signals")
        return Hypothesis(
            hypothesis_id="HYP-CAPACITY",
            title="Traffic spike or exhausted runtime capacity",
            confidence=clamp(score),
            primary_service=service,
            evidence=evidence,
            why="Traffic and capacity indicators can explain broad latency and error symptoms even without a code change.",
            suggested_validation=[
                "Compare traffic shape with historical same-day baseline.",
                "Check autoscaling decisions, queue depth, CPU saturation, and memory pressure.",
                "Temporarily scale replicas and observe whether latency falls.",
            ],
            counter_evidence=["If QPS and resource saturation are flat, this should not be the primary cause."],
        )

    def _cache_auth_hypothesis(self, service: str, log_text: str, keyword_names: set[str], changes: list[dict], anomalies: list[dict]) -> Hypothesis:
        cache_or_auth = any(word in log_text for word in ["cache", "auth", "permission", "token"])
        related_changes = [
            item
            for item in changes
            if any(keyword in {"cache", "auth", "permission"} for keyword in item.get("keywords", []))
        ]
        error_anomalies = [
            item
            for item in anomalies
            if "error" in item["metric"].lower() or "5xx" in item["metric"].lower()
        ]
        hard_error_signal = any(word in log_text for word in ["5xx", "500", "exception", "failed"])
        score = (
            0.12
            + (0.28 if cache_or_auth else 0)
            + (0.26 if related_changes else 0)
            + (0.12 if error_anomalies else 0)
            + (0.06 if hard_error_signal else 0)
        )
        evidence = []
        if cache_or_auth:
            evidence.append("Logs mention cache/auth/permission failures")
        if related_changes:
            evidence.append(f"Recent cache/auth related change: {related_changes[0]['service']} {related_changes[0]['version']}")
        if error_anomalies:
            evidence.append(f"Error metric anomaly: {error_anomalies[0]['metric']} peaked at {error_anomalies[0]['peak']}")
        if hard_error_signal:
            evidence.append("Logs include hard failure signals on the auth/cache path")
        return Hypothesis(
            hypothesis_id="HYP-CACHE-AUTH",
            title="Cache, token, or authorization path regression",
            confidence=clamp(score),
            primary_service=service,
            evidence=evidence,
            why="Cache/auth faults often create sharp 401/403/5xx spikes and are strongly linked to configuration changes.",
            suggested_validation=[
                "Inspect cache hit rate, token verification latency, and authorization error classes.",
                "Check whether invalidating cache entries or rolling back config resolves symptoms.",
                "Replay a known failing request with full auth debug logs enabled.",
            ],
            counter_evidence=["If failures are not correlated with auth/cache code paths, downgrade this hypothesis."],
        )

