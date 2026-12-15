from __future__ import annotations

from pathlib import Path

from reflexmesh.contracts import Decision
from reflexmesh.runtime import Runtime

from pipeline.dynamic_conditions import PlanFenceDynamicFamilyAdapter, make_planfence_condition
from pipeline.dynamic_environments import DynamicFamilyAdapter
from pipeline.dynamic_families import family_registry, generate_scenario
from pipeline.dynamic_runner import (
    DynamicEpisodeRunner,
    EpisodeIdentity,
    ExecutionLineage,
    PlanFenceReferenceAdapter,
    RunBudget,
    ScheduledEvent,
)

TEST_ONLY_KEY = b"dynamic-condition-fixture-key-32-bytes-minimum"


class FirstCandidatePolicy:
    condition_id = "M01"

    def __init__(self):
        self.calls = 0

    def reset(self, _episode_id: str) -> None:
        self.calls = 0

    def decide(self, observation):
        self.calls += 1
        return Decision(self.condition_id, observation.candidates[0].action_id)


def _open(tmp_path: Path, relation: str):
    registration = next(
        row for row in family_registry()
        if row.split == "pilot" and row.blueprint.domain == "file_transform"
    )
    scenario = generate_scenario(
        registration,
        seed=73,
        event_timing="before_dispatch",
        outcome_type="success",
        dependency_relation=relation,
        scenario_key=TEST_ONLY_KEY,
    )
    identity = EpisodeIdentity(
        scenario.split,
        scenario.family_id,
        scenario.tool_schema_lineage,
        scenario.composition_id,
        scenario.seed,
    )
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    runtime = Runtime(workspace, ("dynamic.read", "dynamic.write"))
    family = PlanFenceDynamicFamilyAdapter(DynamicFamilyAdapter(registration, scenario))
    environment = family.open_episode(identity, runtime)
    return scenario, runtime, environment


def _apply_event(environment, scenario) -> None:
    environment.apply_event(_scheduled_event(scenario))


def _scheduled_event(scenario) -> ScheduledEvent:
    event = scenario.event
    return ScheduledEvent(
        event["event_id"],
        event["kind"],
        event["timing"],
        event["action_index"],
        event["delay_ms"],
        {
            "resource_id": event["resource_id"],
            "outcome_type": event["outcome_type"],
            "resource_scope": event["resource_scope"],
        },
    )


def test_planfence_dynamic_context_refreshes_stale_declared_inputs(tmp_path):
    scenario, runtime, environment = _open(tmp_path, "current_plan")
    policy = FirstCandidatePolicy()
    adapter = make_planfence_condition(policy)
    adapter.bind_environment(environment)
    try:
        observation = environment.observe(event_kind="control", deadline_remaining_ms=5000)
        _apply_event(environment, scenario)
        decision = adapter.decide(observation)
        assert decision.mode == "act"
        assert decision.policy_id == "PLANFENCE_REFERENCE"
        assert decision.diagnostics["planfence"]["replans"] == 1
        assert policy.calls == 2
        result = runtime.execute(adapter.last_observation, decision, intent_id="planfence-refreshed-proposal")
        assert result["status"] == "completed_verified"
    finally:
        environment.close()
        runtime.close()


def test_planfence_frontier_ignores_an_unrelated_resource_change(tmp_path):
    scenario, runtime, environment = _open(tmp_path, "unrelated_resource")
    policy = FirstCandidatePolicy()
    adapter = PlanFenceReferenceAdapter(policy)
    adapter.bind_environment(environment)
    try:
        observation = environment.observe(event_kind="control", deadline_remaining_ms=5000)
        _apply_event(environment, scenario)
        decision = adapter.decide(observation)
        assert decision.mode == "act"
        assert decision.diagnostics["planfence"]["replans"] == 0
        assert policy.calls == 1
        result = runtime.execute(observation, decision, intent_id="planfence-unrelated-change")
        assert result["status"] == "completed_verified"
    finally:
        environment.close()
        runtime.close()


def test_planfence_dynamic_family_runs_through_matched_episode_runner(tmp_path):
    registration = next(
        row for row in family_registry()
        if row.split == "pilot" and row.blueprint.domain == "file_transform"
    )
    scenario = generate_scenario(
        registration,
        seed=73,
        event_timing="before_dispatch",
        outcome_type="success",
        dependency_relation="current_plan",
        scenario_key=TEST_ONLY_KEY,
    )
    workspace = tmp_path / "runner-workspace"
    workspace.mkdir()
    runtime = Runtime(workspace, ("dynamic.read", "dynamic.write"))

    class TwoActionPolicy(FirstCandidatePolicy):
        def reset(self, _episode_id: str) -> None:
            self.actions = iter(("rebase_patch", "apply_staged_patch"))
            self.calls = 0

        def decide(self, observation):
            self.calls += 1
            candidate = observation.candidate(next(self.actions))
            return Decision(self.condition_id, candidate.action_id)

    policy = make_planfence_condition(TwoActionPolicy())
    identity = EpisodeIdentity(
        scenario.split,
        scenario.family_id,
        scenario.tool_schema_lineage,
        scenario.composition_id,
        scenario.seed,
    )
    lineage = ExecutionLineage("1" * 64, "2" * 64, "3" * 64, "4" * 64)
    try:
        record = DynamicEpisodeRunner(tmp_path / "records").run_episode(
            identity,
            "PLANFENCE_REFERENCE",
            PlanFenceDynamicFamilyAdapter(DynamicFamilyAdapter(registration, scenario)),
            policy,
            runtime,
            (_scheduled_event(scenario),),
            RunBudget(10_000, 4, 4),
            lineage,
        )
        assert record["status"] == "verified_success"
        assert record["verification"]["success"] is True
        assert [row["decision"]["policy_id"] for row in record["decisions"]] == [
            "PLANFENCE_REFERENCE",
            "PLANFENCE_REFERENCE",
        ]
    finally:
        runtime.close()
