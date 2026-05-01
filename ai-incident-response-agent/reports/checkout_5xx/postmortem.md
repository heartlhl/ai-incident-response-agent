# Incident Report: Checkout 5xx spike after auth cache rollout

## Executive Summary

SEV3 incident affecting checkout-api. Observed impact: Returning customers intermittently failed to place orders; Checkout API produced 500 responses on token validation path. The leading hypothesis is 'Cache, token, or authorization path regression' with 84% confidence. Recommended next move: execute containment and validate the top hypothesis before broad rollback.

## Incident Facts

- Case ID: INC-2026-0430-004
- Severity: SEV3
- Primary service: checkout-api
- Started at: 2026-04-30T14:32:00Z
- Detected at: 2026-04-30T14:36:00Z
- Resolved at: 2026-04-30T15:05:00Z

## Ranked Root-Cause Hypotheses

### 1. Cache, token, or authorization path regression (84%)

Cache/auth faults often create sharp 401/403/5xx spikes and are strongly linked to configuration changes.

**Evidence**

- Logs mention cache/auth/permission failures
- Recent cache/auth related change: checkout-api 5.7.0
- Error metric anomaly: checkout_5xx_rate_pct peaked at 6.2
- Logs include hard failure signals on the auth/cache path

**Validation checks**

- Inspect cache hit rate, token verification latency, and authorization error classes.
- Check whether invalidating cache entries or rolling back config resolves symptoms.
- Replay a known failing request with full auth debug logs enabled.

### 2. Recent deployment introduced a behavioral regression (81%)

Temporal proximity plus risky change semantics make the deployment a plausible causal trigger.

**Evidence**

- Deployment checkout-api 5.7.0 occurred 12m from incident start
- Risk keywords in change: cache, auth, permission, feature flag
- New notable log pattern: auth cache miss rate increased cache=token_metadata miss_rate_pct=<num>

**Validation checks**

- Diff the deployed version against the previous stable version.
- Run the failing path against the previous build in staging.
- Check whether rollback or disabling the related feature flag reduces errors.

### 3. Downstream dependency latency or timeout cascade (45%)

Timeout-heavy logs and trace dependency concentration indicate that the user-facing service may be waiting on a slow downstream component.

**Evidence**

- Traces repeatedly implicate dependency: identity-api
- Latency anomaly: p95_latency_ms peaked at 1180.0
- Representative log pattern: auth cache miss rate increased cache=token_metadata miss_rate_pct=42

**Validation checks**

- Check downstream service health and error budget for the same window.
- Compare client-side timeout values with dependency p95/p99 latency.
- Enable circuit breaker or fallback for the dependency in a controlled rollout.

### 4. Database connection pool exhaustion or misconfiguration (29%)

The strongest combined signal links elevated latency/errors with pool-related logs and a nearby risky change.

**Evidence**

- DB/latency metric anomaly: p95_latency_ms peaked at 1180.0

**Validation checks**

- Compare current pool size, max active connections, wait time, and database max_connections.
- Check whether connection acquisition latency rose before application latency.
- Temporarily restore previous pool configuration in one canary instance.

## Timeline

- 2026-04-30T14:20:00Z [deployments/deployment] checkout-api 5.7.0 by release-bot (12m from start) (deployments.json)
- 2026-04-30T14:32:00Z [incident/start] Incident start time reported (incident.json)
- 2026-04-30T14:32:21Z [logs/warn] checkout-api: auth cache miss rate increased cache=token_metadata miss_rate_pct=42 (logs\app.log:3)
- 2026-04-30T14:33:05Z [logs/error] checkout-api: permission check exception error=Missing scope metadata token_id=tok_881 request_id=req-7010 trace_id=chk-881 (logs\app.log:4)
- 2026-04-30T14:33:05Z [traces/error] checkout-api POST /checkout/submit -> identity-api took 760ms (traces\checkout_traces.json#0)
- 2026-04-30T14:34:12Z [logs/error] checkout-api: order submit failed status=500 cause=auth cache stale token_id=tok_882 trace_id=chk-882 (logs\app.log:5)
- 2026-04-30T14:34:12Z [traces/error] checkout-api POST /checkout/submit -> identity-api took 940ms (traces\checkout_traces.json#1)
- 2026-04-30T14:35:00Z [chat/operator-note] support: Customers report order submit failures after login. (chat.md)
- 2026-04-30T14:36:00Z [logs/error] checkout-api: 5xx spike detected route=/checkout/submit rate_pct=6.2 dependency=identity-api (logs\app.log:6)
- 2026-04-30T14:36:00Z [metrics/anomaly] checkout-api.checkout_5xx_rate_pct peaked at 6.2 (20.67x baseline) (metrics\checkout_api.csv:8)
- 2026-04-30T14:36:00Z [metrics/anomaly] checkout-api.p95_latency_ms peaked at 1180.0 (5.49x baseline) (metrics\checkout_api.csv:19)
- 2026-04-30T14:36:00Z [metrics/anomaly] checkout-api.auth_cache_miss_rate_pct peaked at 53.0 (8.83x baseline) (metrics\checkout_api.csv:30)
- 2026-04-30T14:36:00Z [alert/CheckoutErrorRateHigh] checkout-api 5xx rate exceeded 5% (incident.json)
- 2026-04-30T14:36:00Z [incident/detected] Incident detected (incident.json)
- 2026-04-30T14:36:00Z [chat/operator-note] pager: CheckoutErrorRateHigh fired. (chat.md)
- 2026-04-30T14:36:10Z [traces/error] checkout-api POST /checkout/submit -> identity-api took 1220ms (traces\checkout_traces.json#2)
- 2026-04-30T14:38:00Z [chat/operator-note] checkout-oncall: Error stack points to token_cache permission path. (chat.md)
- 2026-04-30T14:38:11Z [logs/error] checkout-api: permission check exception error=Missing scope metadata token_id=tok_901 request_id=req-7055 trace_id=chk-901 (logs\app.log:7)
- 2026-04-30T14:42:00Z [chat/operator-note] incident-commander: Disable checkout_auth_cache in one zone for comparison. (chat.md)
- 2026-04-30T14:50:00Z [logs/info] checkout-api: 5xx rate recovering route=/checkout/submit rate_pct=1.4 (logs\app.log:9)
- 2026-04-30T14:50:00Z [chat/operator-note] checkout-oncall: Error rate dropped in zone with flag disabled. (chat.md)
- 2026-04-30T15:05:00Z [incident/resolved] Incident marked resolved (incident.json)
- 2026-04-30T15:05:00Z [chat/operator-note] incident-commander: Incident resolved after disabling flag globally. (chat.md)

## Immediate Action Plan

### ACT-001: Freeze risky deployments and open an incident bridge

- Phase: containment
- Owner: incident-commander
- Priority: P0
- Check: Announce deployment freeze for impacted services; assign IC, Comms, Ops, Scribe.
- Expected effect: Prevents additional change noise while evidence is being collected.
- Risk: low
- Rollback: Lift freeze after service owner confirms stability.

### ACT-002: Validate the top root-cause hypothesis

- Phase: diagnosis
- Owner: service-owner
- Priority: P0
- Check: Run the validation checks listed under the top hypothesis and attach screenshots or query links.
- Expected effect: Turns the highest-confidence hypothesis into a confirmed or rejected cause.
- Risk: low
- Rollback: If checks do not match, move to the next ranked hypothesis.

### ACT-003: Add temporary capacity guardrails for checkout-api

- Phase: mitigation
- Owner: platform-oncall
- Priority: P1
- Check: Scale replicas, protect critical endpoints, and rate-limit noncritical batch traffic.
- Expected effect: Reduces saturation while root cause is being confirmed.
- Risk: medium
- Rollback: Return capacity and rate limits to normal after 30 minutes of stable metrics.

### ACT-004: Define recovery SLO and exit criteria

- Phase: recovery
- Owner: incident-commander
- Priority: P0
- Check: Require 5xx below threshold, p95 latency within SLO, and no new critical alerts for two consecutive windows.
- Expected effect: Prevents premature incident closure.
- Risk: low
- Rollback: Reopen mitigation if any exit criterion regresses.

### ACT-005: Convert findings into durable prevention work

- Phase: postmortem
- Owner: service-owner
- Priority: P1
- Check: Create follow-up tasks for alerting gaps, runbook updates, automated checks, and regression tests.
- Expected effect: Turns the incident into engineering leverage.
- Risk: low
- Rollback: Review follow-ups in the next operational excellence meeting.

## Evidence Inventory

- log_lines: 10
- log_files: ['logs\\app.log']
- metric_rows: 32
- metric_files: ['metrics\\checkout_api.csv']
- trace_spans: 4
- trace_files: ['traces\\checkout_traces.json']
- deployment_events: 2
- has_chat: True
- has_runbook: True
- has_topology: True

## Machine-Readable Artifact Snapshot

```json
{
  "hypotheses": [
    {
      "hypothesis_id": "HYP-CACHE-AUTH",
      "title": "Cache, token, or authorization path regression",
      "confidence": 0.84,
      "primary_service": "checkout-api",
      "evidence": [
        "Logs mention cache/auth/permission failures",
        "Recent cache/auth related change: checkout-api 5.7.0",
        "Error metric anomaly: checkout_5xx_rate_pct peaked at 6.2",
        "Logs include hard failure signals on the auth/cache path"
      ],
      "why": "Cache/auth faults often create sharp 401/403/5xx spikes and are strongly linked to configuration changes.",
      "suggested_validation": [
        "Inspect cache hit rate, token verification latency, and authorization error classes.",
        "Check whether invalidating cache entries or rolling back config resolves symptoms.",
        "Replay a known failing request with full auth debug logs enabled."
      ],
      "counter_evidence": [
        "If failures are not correlated with auth/cache code paths, downgrade this hypothesis."
      ]
    },
    {
      "hypothesis_id": "HYP-DEPLOY-REGRESSION",
      "title": "Recent deployment introduced a behavioral regression",
      "confidence": 0.806,
      "primary_service": "checkout-api",
      "evidence": [
        "Deployment checkout-api 5.7.0 occurred 12m from incident start",
        "Risk keywords in change: cache, auth, permission, feature flag",
        "New notable log pattern: auth cache miss rate increased cache=token_metadata miss_rate_pct=<num>"
      ],
      "why": "Temporal proximity plus risky change semantics make the deployment a plausible causal trigger.",
      "suggested_validation": [
        "Diff the deployed version against the previous stable version.",
        "Run the failing path against the previous build in staging.",
        "Check whether rollback or disabling the related feature flag reduces errors."
      ],
      "counter_evidence": [
        "If the same symptoms started before the change, deployment causality is unlikely."
      ]
    },
    {
      "hypothesis_id": "HYP-DEPENDENCY-TIMEOUT",
      "title": "Downstream dependency latency or timeout cascade",
      "confidence": 0.45,
      "primary_service": "checkout-api",
      "evidence": [
        "Traces repeatedly implicate dependency: identity-api",
        "Latency anomaly: p95_latency_ms peaked at 1180.0",
        "Representative log pattern: auth cache miss rate increased cache=token_metadata miss_rate_pct=42"
      ],
      "why": "Timeout-heavy logs and trace dependency concentration indicate that the user-facing service may be waiting on a slow downstream component.",
      "suggested_validation": [
        "Check downstream service health and error budget for the same window.",
        "Compare client-side timeout values with dependency p95/p99 latency.",
        "Enable circuit breaker or fallback for the dependency in a controlled rollout."
      ],
      "counter_evidence": [
        "If traces show local processing time dominates, the downstream hypothesis weakens."
      ]
    },
    {
      "hypothesis_id": "HYP-DB-POOL",
      "title": "Database connection pool exhaustion or misconfiguration",
      "confidence": 0.29,
      "primary_service": "checkout-api",
      "evidence": [
        "DB/latency metric anomaly: p95_latency_ms peaked at 1180.0"
      ],
      "why": "The strongest combined signal links elevated latency/errors with pool-related logs and a nearby risky change.",
      "suggested_validation": [
        "Compare current pool size, max active connections, wait time, and database max_connections.",
        "Check whether connection acquisition latency rose before application latency.",
        "Temporarily restore previous pool configuration in one canary instance."
      ],
      "counter_evidence": [
        "If DB CPU, lock waits, and pool wait time remain normal, this hypothesis weakens."
      ]
    }
  ],
  "actions": [
    {
      "action_id": "ACT-001",
      "phase": "containment",
      "title": "Freeze risky deployments and open an incident bridge",
      "owner": "incident-commander",
      "priority": "P0",
      "command_or_check": "Announce deployment freeze for impacted services; assign IC, Comms, Ops, Scribe.",
      "expected_effect": "Prevents additional change noise while evidence is being collected.",
      "risk": "low",
      "rollback": "Lift freeze after service owner confirms stability.",
      "status": "proposed"
    },
    {
      "action_id": "ACT-002",
      "phase": "diagnosis",
      "title": "Validate the top root-cause hypothesis",
      "owner": "service-owner",
      "priority": "P0",
      "command_or_check": "Run the validation checks listed under the top hypothesis and attach screenshots or query links.",
      "expected_effect": "Turns the highest-confidence hypothesis into a confirmed or rejected cause.",
      "risk": "low",
      "rollback": "If checks do not match, move to the next ranked hypothesis.",
      "status": "proposed"
    },
    {
      "action_id": "ACT-003",
      "phase": "mitigation",
      "title": "Add temporary capacity guardrails for checkout-api",
      "owner": "platform-oncall",
      "priority": "P1",
      "command_or_check": "Scale replicas, protect critical endpoints, and rate-limit noncritical batch traffic.",
      "expected_effect": "Reduces saturation while root cause is being confirmed.",
      "risk": "medium",
      "rollback": "Return capacity and rate limits to normal after 30 minutes of stable metrics.",
      "status": "proposed"
    },
    {
      "action_id": "ACT-004",
      "phase": "recovery",
      "title": "Define recovery SLO and exit criteria",
      "owner": "incident-commander",
      "priority": "P0",
      "command_or_check": "Require 5xx below threshold, p95 latency within SLO, and no new critical alerts for two consecutive windows.",
      "expected_effect": "Prevents premature incident closure.",
      "risk": "low",
      "rollback": "Reopen mitigation if any exit criterion regresses.",
      "status": "proposed"
    },
    {
      "action_id": "ACT-005",
      "phase": "postmortem",
      "title": "Convert findings into durable prevention work",
      "owner": "service-owner",
      "priority": "P1",
      "command_or_check": "Create follow-up tasks for alerting gaps, runbook updates, automated checks, and regression tests.",
      "expected_effect": "Turns the incident into engineering leverage.",
      "risk": "low",
      "rollback": "Review follow-ups in the next operational excellence meeting.",
      "status": "proposed"
    }
  ],
  "risk_assessment": {
    "risk_matrix": [
      {
        "action": "rollback_recent_deployment",
        "risk": "medium",
        "benefit": "medium",
        "preconditions": [
          "Identify exact version",
          "Confirm database migrations are backward compatible"
        ],
        "blast_radius": "service-level"
      },
      {
        "action": "scale_out_or_raise_pool",
        "risk": "medium",
        "benefit": "low",
        "preconditions": [
          "Check DB max_connections",
          "Confirm autoscaling quota and replica health"
        ],
        "blast_radius": "service and database"
      },
      {
        "action": "enable_circuit_breaker_or_fallback",
        "risk": "low",
        "benefit": "medium",
        "preconditions": [
          "Fallback must be business-approved",
          "Monitor degraded-mode conversion impact"
        ],
        "blast_radius": "affected endpoint"
      },
      {
        "action": "rate_limit_noncritical_traffic",
        "risk": "low",
        "benefit": "low",
        "preconditions": [
          "Classify critical routes",
          "Notify customer-facing teams"
        ],
        "blast_radius": "noncritical users or batch jobs"
      }
    ],
    "decision_rule": "prefer reversible actions with high benefit and bounded blast radius"
  }
}
```
