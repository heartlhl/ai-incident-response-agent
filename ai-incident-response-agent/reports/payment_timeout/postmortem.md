# Incident Report: Payment API latency and checkout timeout spike

## Executive Summary

SEV2 incident affecting payment-api. Observed impact: Checkout requests timed out for a subset of users; Payment confirmation page intermittently returned 503. The leading hypothesis is 'Database connection pool exhaustion or misconfiguration' with 95% confidence. Recommended next move: execute containment and validate the top hypothesis before broad rollback.

## Incident Facts

- Case ID: INC-2026-0429-001
- Severity: SEV2
- Primary service: payment-api
- Started at: 2026-04-29T10:04:00Z
- Detected at: 2026-04-29T10:08:00Z
- Resolved at: not provided

## Ranked Root-Cause Hypotheses

### 1. Database connection pool exhaustion or misconfiguration (95%)

The strongest combined signal links elevated latency/errors with pool-related logs and a nearby risky change.

**Evidence**

- Pool metric anomaly: db_pool_used_pct peaked at 100.0
- DB/latency metric anomaly: p95_latency_ms peaked at 4200.0
- Recent risky change: payment-api 2.18.0
- Logs contain connection-pool exhaustion signals

**Validation checks**

- Compare current pool size, max active connections, wait time, and database max_connections.
- Check whether connection acquisition latency rose before application latency.
- Temporarily restore previous pool configuration in one canary instance.

### 2. Recent deployment introduced a behavioral regression (81%)

Temporal proximity plus risky change semantics make the deployment a plausible causal trigger.

**Evidence**

- Deployment payment-api 2.18.0 occurred 12m from incident start
- Risk keywords in change: connection pool, timeout, database, config
- New notable log pattern: client wait increased app=payment-api wait_ms_p95=<num>

**Validation checks**

- Diff the deployed version against the previous stable version.
- Run the failing path against the previous build in staging.
- Check whether rollback or disabling the related feature flag reduces errors.

### 3. Downstream dependency latency or timeout cascade (70%)

Timeout-heavy logs and trace dependency concentration indicate that the user-facing service may be waiting on a slow downstream component.

**Evidence**

- Logs contain timeout signals
- Traces repeatedly implicate dependency: payment-db
- Latency anomaly: p95_latency_ms peaked at 4200.0
- Representative log pattern: client wait increased app=payment-api wait_ms_p95=910

**Validation checks**

- Check downstream service health and error budget for the same window.
- Compare client-side timeout values with dependency p95/p99 latency.
- Enable circuit breaker or fallback for the dependency in a controlled rollout.

### 4. Cache, token, or authorization path regression (58%)

Cache/auth faults often create sharp 401/403/5xx spikes and are strongly linked to configuration changes.

**Evidence**

- Logs mention cache/auth/permission failures
- Error metric anomaly: error_rate_pct peaked at 5.1
- Logs include hard failure signals on the auth/cache path

**Validation checks**

- Inspect cache hit rate, token verification latency, and authorization error classes.
- Check whether invalidating cache entries or rolling back config resolves symptoms.
- Replay a known failing request with full auth debug logs enabled.

## Timeline

- 2026-04-29T09:52:00Z [deployments/deployment] payment-api 2.18.0 by release-bot (12m from start) (deployments.json)
- 2026-04-29T10:04:00Z [incident/start] Incident start time reported (incident.json)
- 2026-04-29T10:04:16Z [logs/warn] payment-api: db connection pool wait exceeded threshold wait_ms=850 active=20 idle=0 max=20 trace_id=pay-1002 (logs\app.log:3)
- 2026-04-29T10:04:30Z [traces/ok] payment-api POST /payments/authorize -> payment-db took 1190ms (traces\payment_traces.json#0)
- 2026-04-29T10:05:00Z [logs/warn] payment-db: client wait increased app=payment-api wait_ms_p95=910 (logs\db.log:2)
- 2026-04-29T10:05:18Z [logs/warn] payment-api: slow query detected query=insert_payment_attempt duration_ms=1420 trace_id=pay-1005 (logs\app.log:4)
- 2026-04-29T10:06:00Z [metrics/anomaly] payment-api.db_pool_used_pct peaked at 100.0 (2.5x baseline) (metrics\payment_api.csv:29)
- 2026-04-29T10:06:22Z [logs/error] payment-api: connection pool exhausted after 1800ms active=20 max=20 request_id=req-4431 trace_id=pay-1010 (logs\app.log:5)
- 2026-04-29T10:06:35Z [traces/timeout] payment-api POST /payments/authorize -> payment-db took 2110ms (traces\payment_traces.json#1)
- 2026-04-29T10:07:00Z [logs/warn] payment-db: client wait increased app=payment-api wait_ms_p95=1630 (logs\db.log:3)
- 2026-04-29T10:07:00Z [chat/operator-note] checkout-oncall: Seeing checkout timeout reports from support, mostly card payments. (chat.md)
- 2026-04-29T10:07:03Z [logs/error] payment-api: payment authorization failed error=Timeout waiting for database connection request_id=req-4438 trace_id=pay-1019 (logs\app.log:6)
- 2026-04-29T10:08:00Z [alert/PaymentHighLatency] payment-api p95 latency exceeded 2500ms for 5 minutes (incident.json)
- 2026-04-29T10:08:00Z [incident/detected] Incident detected (incident.json)
- 2026-04-29T10:08:00Z [chat/operator-note] pager: PaymentHighLatency fired for payment-api. (chat.md)
- 2026-04-29T10:08:09Z [logs/error] checkout-api: upstream payment-api returned 503 for POST /checkout/confirm request_id=req-4512 trace_id=chk-2004 (logs\app.log:7)
- 2026-04-29T10:08:11Z [traces/5xx] checkout-api POST /checkout/confirm -> payment-api took 4420ms (traces\payment_traces.json#2)
- 2026-04-29T10:09:44Z [logs/warn] payment-api: fraud_check call timed out after 1800ms merchant_id=8841 trace_id=pay-1032 (logs\app.log:8)
- 2026-04-29T10:09:44Z [traces/timeout] payment-api POST /payments/authorize -> fraud-check took 1830ms (traces\payment_traces.json#3)
- 2026-04-29T10:10:00Z [metrics/anomaly] payment-api.p95_latency_ms peaked at 4200.0 (15.0x baseline) (metrics\payment_api.csv:9)
- 2026-04-29T10:10:00Z [metrics/anomaly] payment-api.error_rate_pct peaked at 5.1 (17.0x baseline) (metrics\payment_api.csv:20)
- 2026-04-29T10:10:00Z [chat/operator-note] incident-commander: Bridge opened. Freeze payment and checkout deploys. (chat.md)
- 2026-04-29T10:10:10Z [logs/error] payment-api: connection pool exhausted after 1800ms active=20 max=20 request_id=req-4570 trace_id=pay-1038 (logs\app.log:9)
- 2026-04-29T10:11:00Z [alert/Checkout5xxRate] checkout 5xx rate exceeded 3% (incident.json)
- 2026-04-29T10:11:21Z [logs/error] checkout-api: 5xx spike detected route=/checkout/confirm rate_pct=4.8 dependency=payment-api (logs\app.log:10)
- 2026-04-29T10:12:15Z [logs/warn] payment-api: db connection pool wait exceeded threshold wait_ms=1700 active=20 idle=0 max=20 trace_id=pay-1049 (logs\app.log:11)
- 2026-04-29T10:13:00Z [chat/operator-note] payment-owner: Recent release touched DB pool config and fraud-check timeout. (chat.md)
- 2026-04-29T10:13:59Z [logs/error] payment-api: payment authorization failed error=Timeout waiting for database connection request_id=req-4621 trace_id=pay-1057 (logs\app.log:12)
- 2026-04-29T10:13:59Z [traces/timeout] payment-api POST /payments/authorize -> payment-db took 2550ms (traces\payment_traces.json#4)
- 2026-04-29T10:14:00Z [logs/warn] payment-db: client wait increased app=payment-api wait_ms_p95=1840 (logs\db.log:5)
- 2026-04-29T10:16:00Z [chat/operator-note] db-oncall: DB CPU is only 45%, but active connections are pinned near max for payment-api. (chat.md)
- 2026-04-29T10:17:08Z [logs/warn] payment-api: circuit open for notification-api after downstream timeout trace_id=pay-1068 (logs\app.log:13)
- 2026-04-29T10:19:00Z [chat/operator-note] payment-owner: Pool wait time jumped after deployment. Preparing canary rollback. (chat.md)
- 2026-04-29T10:26:00Z [chat/operator-note] incident-commander: Canary rollback reduced latency in one zone. Proceeding with broader rollback. (chat.md)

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

### ACT-003: Canary rollback or config restore for payment-api

- Phase: mitigation
- Owner: release-manager
- Priority: P0
- Check: Rollback one canary shard or restore the previous config; compare 5xx, latency, and pool wait for 10 minutes.
- Expected effect: Confirms whether the recent change is causal while limiting blast radius.
- Risk: medium
- Rollback: Re-apply the new version/config only after metrics remain stable.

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

- log_lines: 21
- log_files: ['logs\\app.log', 'logs\\db.log']
- metric_rows: 43
- metric_files: ['metrics\\payment_api.csv']
- trace_spans: 6
- trace_files: ['traces\\payment_traces.json']
- deployment_events: 3
- has_chat: True
- has_runbook: True
- has_topology: True

## Machine-Readable Artifact Snapshot

```json
{
  "hypotheses": [
    {
      "hypothesis_id": "HYP-DB-POOL",
      "title": "Database connection pool exhaustion or misconfiguration",
      "confidence": 0.95,
      "primary_service": "payment-api",
      "evidence": [
        "Pool metric anomaly: db_pool_used_pct peaked at 100.0",
        "DB/latency metric anomaly: p95_latency_ms peaked at 4200.0",
        "Recent risky change: payment-api 2.18.0",
        "Logs contain connection-pool exhaustion signals"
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
    },
    {
      "hypothesis_id": "HYP-DEPLOY-REGRESSION",
      "title": "Recent deployment introduced a behavioral regression",
      "confidence": 0.806,
      "primary_service": "payment-api",
      "evidence": [
        "Deployment payment-api 2.18.0 occurred 12m from incident start",
        "Risk keywords in change: connection pool, timeout, database, config",
        "New notable log pattern: client wait increased app=payment-api wait_ms_p95=<num>"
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
      "confidence": 0.7,
      "primary_service": "payment-api",
      "evidence": [
        "Logs contain timeout signals",
        "Traces repeatedly implicate dependency: payment-db",
        "Latency anomaly: p95_latency_ms peaked at 4200.0",
        "Representative log pattern: client wait increased app=payment-api wait_ms_p95=910"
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
      "hypothesis_id": "HYP-CACHE-AUTH",
      "title": "Cache, token, or authorization path regression",
      "confidence": 0.58,
      "primary_service": "payment-api",
      "evidence": [
        "Logs mention cache/auth/permission failures",
        "Error metric anomaly: error_rate_pct peaked at 5.1",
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
      "title": "Canary rollback or config restore for payment-api",
      "owner": "release-manager",
      "priority": "P0",
      "command_or_check": "Rollback one canary shard or restore the previous config; compare 5xx, latency, and pool wait for 10 minutes.",
      "expected_effect": "Confirms whether the recent change is causal while limiting blast radius.",
      "risk": "medium",
      "rollback": "Re-apply the new version/config only after metrics remain stable.",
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
        "benefit": "high",
        "preconditions": [
          "Identify exact version",
          "Confirm database migrations are backward compatible"
        ],
        "blast_radius": "service-level"
      },
      {
        "action": "scale_out_or_raise_pool",
        "risk": "medium",
        "benefit": "high",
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
        "benefit": "medium",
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
