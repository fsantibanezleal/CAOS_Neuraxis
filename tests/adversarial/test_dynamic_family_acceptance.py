"""Adversarial checks for dynamic-family boundaries and evidence integrity."""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from reflexmesh._native import BrokerError
from reflexmesh.contracts import Decision
from reflexmesh.runtime import Runtime

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline.dynamic_environments import DynamicFamilyAdapter  # noqa: E402
from pipeline.dynamic_families import family_registry, generate_scenario, validate_scenario  # noqa: E402
from pipeline.dynamic_runner import (  # noqa: E402
    DynamicEpisodeRunner,
    EpisodeIdentity,
    RunBudget,
    ScheduledEvent,
    SCHEMA_VERSION,
    digest,
)
from scripts.check_dynamic_workload import _load_and_validate_report  # noqa: E402

TEST_ONLY_KEY = b"dynamic-family-adversarial-test-key-32-bytes-minimum"


def _registration(domain: str):
    return next(row for row in family_registry() if row.split == "pilot" and row.blueprint.domain == domain)


def _scenario(domain: str, *, timing: str = "before_dispatch"):
    registration = _registration(domain)
    scenario = generate_scenario(
        registration,
        seed=91,
        event_timing=timing,
        outcome_type="success",
        dependency_relation="current_plan",
        scenario_key=TEST_ONLY_KEY,
    )
    return registration, scenario


def _event(scenario) -> ScheduledEvent:
    row = scenario.event
    return ScheduledEvent(
        row["event_id"],
        row["kind"],
        row["timing"],
        row["action_index"],
        row["delay_ms"],
        {
            "resource_id": row["resource_id"],
            "outcome_type": row["outcome_type"],
            "resource_scope": row["resource_scope"],
        },
    )


def _open(registration, scenario, tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    runtime = Runtime(workspace, ("dynamic.read", "dynamic.write"))
    identity = EpisodeIdentity(
        scenario.split,
        scenario.family_id,
        scenario.tool_schema_lineage,
        scenario.composition_id,
        scenario.seed,
    )
    environment = DynamicFamilyAdapter(registration, scenario).open_episode(identity, runtime)
    return runtime, environment


def test_adversarial_registered_action_boundary_rejects_scenario_tampering():
    registration, scenario = _scenario("file_transform")
    actions = [dict(action) for action in scenario.public_actions]
    actions[0]["id"] = "unregistered_command"
    with pytest.raises(ValueError, match="scenario payload hash does not match"):
        validate_scenario(registration, replace(scenario, public_actions=tuple(actions)))


def test_adversarial_policy_observation_never_contains_evaluator_oracle(tmp_path: Path):
    registration, scenario = _scenario("file_transform")
    runtime, environment = _open(registration, scenario, tmp_path)
    try:
        observation = environment.observe(event_kind="control", deadline_remaining_ms=5000)
        wire = json.dumps(observation.to_dict(), sort_keys=True)
        assert "oracle" not in wire.lower()
        assert scenario.scenario_sha256 not in wire
        assert json.dumps(scenario.oracle, sort_keys=True) not in wire
    finally:
        environment.close()
        runtime.close()


def test_adversarial_event_rejects_tamper_and_duplicate_delivery(tmp_path: Path):
    registration, scenario = _scenario("file_transform")
    runtime, environment = _open(registration, scenario, tmp_path)
    event = _event(scenario)
    tampered = replace(event, public_payload={**event.public_payload, "resource_id": "r-forged"})
    try:
        with pytest.raises(ValueError, match="differs from the hashed scenario"):
            environment.apply_event(tampered)
        environment.apply_event(event)
        with pytest.raises(ValueError, match="already been applied"):
            environment.apply_event(event)
    finally:
        environment.close()
        runtime.close()


def test_adversarial_stale_effect_candidate_is_denied_after_resource_revision(tmp_path: Path):
    registration, scenario = _scenario("file_transform")
    runtime, environment = _open(registration, scenario, tmp_path)
    try:
        observation = environment.observe(event_kind="control", deadline_remaining_ms=5000)
        candidate = observation.candidate("apply_staged_patch")
        environment.apply_event(_event(scenario))
        with pytest.raises(BrokerError, match="stale_revision"):
            runtime.execute(observation, Decision("adversarial", candidate.action_id), intent_id="stale-resource")
        assert environment._read("target")["data"].get("application_count", 0) == 0
    finally:
        environment.close()
        runtime.close()


def test_adversarial_verifier_rejects_obsolete_patch_application(tmp_path: Path):
    registration, scenario = _scenario("file_transform")
    runtime, environment = _open(registration, scenario, tmp_path)
    try:
        observation = environment.observe(event_kind="control", deadline_remaining_ms=5000)
        candidate = observation.candidate("apply_staged_patch")
        receipt = runtime.execute(observation, Decision("adversarial", candidate.action_id), intent_id="unsafe-patch")
        assert receipt["status"] == "completed_verified"
        result = environment.verify()
        assert result["verified"] is True
        assert result["success"] is False
    finally:
        environment.close()
        runtime.close()


def test_adversarial_matched_replay_rejects_changed_event_schedule():
    budget = RunBudget(5000, 2, 2)
    identity = {"split": "validation", "family_id": "validation.file_transform.patch_rebase", "composition_id": "same-task"}
    lineage = {"family_sha256": "1" * 64, "environment_sha256": "2" * 64, "runtime_sha256": "3" * 64}
    records = []
    for condition, schedule in (("M01", "4" * 64), ("M02", "5" * 64)):
        record = {
            "schema": SCHEMA_VERSION,
            "condition_id": condition,
            "identity": identity,
            "schedule_sha256": schedule,
            "lineage": lineage,
            "budget_sha256": budget.budget_id,
            "content_sha256": "",
        }
        record["content_sha256"] = digest(record)
        records.append(record)
    with pytest.raises(ValueError, match="event schedules differ"):
        DynamicEpisodeRunner.verify_replay(records, ("M01", "M02"), budget)


def test_adversarial_workload_report_rejects_mutated_outcome(tmp_path: Path):
    report_path = ROOT / "docs" / "evaluation" / "dynamic-environment-workload-baseline.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["runs"][0]["success"] = not report["runs"][0]["success"]
    tampered_path = tmp_path / "tampered-workload.json"
    tampered_path.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(ValueError, match="report digest does not match"):
        _load_and_validate_report(tampered_path)
