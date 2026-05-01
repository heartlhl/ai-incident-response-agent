from __future__ import annotations

from incident_agent.agents.base import Agent
from incident_agent.models import ActionItem, AgentResult, AnalysisState


class ActionPlannerAgent(Agent):
    name = "Action Planner Agent"

    def run(self, state: AnalysisState) -> AgentResult:
        top = state.hypotheses[0] if state.hypotheses else None
        service = top.primary_service if top else state.case.incident.get("service", "unknown")
        actions = [
            ActionItem(
                action_id="ACT-001",
                phase="containment",
                title="Freeze risky deployments and open an incident bridge",
                owner="incident-commander",
                priority="P0",
                command_or_check="Announce deployment freeze for impacted services; assign IC, Comms, Ops, Scribe.",
                expected_effect="Prevents additional change noise while evidence is being collected.",
                risk="low",
                rollback="Lift freeze after service owner confirms stability.",
            ),
            ActionItem(
                action_id="ACT-002",
                phase="diagnosis",
                title="Validate the top root-cause hypothesis",
                owner="service-owner",
                priority="P0",
                command_or_check="Run the validation checks listed under the top hypothesis and attach screenshots or query links.",
                expected_effect="Turns the highest-confidence hypothesis into a confirmed or rejected cause.",
                risk="low",
                rollback="If checks do not match, move to the next ranked hypothesis.",
            ),
        ]

        if top and top.hypothesis_id in {"HYP-DEPLOY-REGRESSION", "HYP-DB-POOL"}:
            actions.append(
                ActionItem(
                    action_id="ACT-003",
                    phase="mitigation",
                    title=f"Canary rollback or config restore for {service}",
                    owner="release-manager",
                    priority="P0",
                    command_or_check="Rollback one canary shard or restore the previous config; compare 5xx, latency, and pool wait for 10 minutes.",
                    expected_effect="Confirms whether the recent change is causal while limiting blast radius.",
                    risk="medium",
                    rollback="Re-apply the new version/config only after metrics remain stable.",
                )
            )
        elif top and top.hypothesis_id == "HYP-DEPENDENCY-TIMEOUT":
            actions.append(
                ActionItem(
                    action_id="ACT-003",
                    phase="mitigation",
                    title="Enable degraded mode for slow dependency",
                    owner="platform-oncall",
                    priority="P0",
                    command_or_check="Turn on circuit breaker/fallback for the implicated dependency and monitor conversion impact.",
                    expected_effect="Cuts cascading timeouts and protects user-facing routes.",
                    risk="low",
                    rollback="Disable degraded mode after dependency p95 and error rate recover.",
                )
            )
        else:
            actions.append(
                ActionItem(
                    action_id="ACT-003",
                    phase="mitigation",
                    title=f"Add temporary capacity guardrails for {service}",
                    owner="platform-oncall",
                    priority="P1",
                    command_or_check="Scale replicas, protect critical endpoints, and rate-limit noncritical batch traffic.",
                    expected_effect="Reduces saturation while root cause is being confirmed.",
                    risk="medium",
                    rollback="Return capacity and rate limits to normal after 30 minutes of stable metrics.",
                )
            )

        actions.extend(
            [
                ActionItem(
                    action_id="ACT-004",
                    phase="recovery",
                    title="Define recovery SLO and exit criteria",
                    owner="incident-commander",
                    priority="P0",
                    command_or_check="Require 5xx below threshold, p95 latency within SLO, and no new critical alerts for two consecutive windows.",
                    expected_effect="Prevents premature incident closure.",
                    risk="low",
                    rollback="Reopen mitigation if any exit criterion regresses.",
                ),
                ActionItem(
                    action_id="ACT-005",
                    phase="postmortem",
                    title="Convert findings into durable prevention work",
                    owner="service-owner",
                    priority="P1",
                    command_or_check="Create follow-up tasks for alerting gaps, runbook updates, automated checks, and regression tests.",
                    expected_effect="Turns the incident into engineering leverage.",
                    risk="low",
                    rollback="Review follow-ups in the next operational excellence meeting.",
                ),
            ]
        )

        state.actions = actions
        state.artifacts["action_plan"] = {"actions": [item.to_dict() for item in actions]}
        return AgentResult(
            agent=self.name,
            summary=f"Generated {len(actions)} response actions across containment, diagnosis, mitigation, recovery, and postmortem.",
            findings=[f"{item.action_id}: {item.title}" for item in actions],
            artifacts=state.artifacts["action_plan"],
            confidence=0.82,
        )

