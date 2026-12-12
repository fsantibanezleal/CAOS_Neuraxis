from __future__ import annotations

import json
from dataclasses import replace

import pytest
from reflexmesh.contracts import Decision
from reflexmesh._native import BrokerError
from reflexmesh.runtime import Runtime

from pipeline.dynamic_environments import DynamicFamilyAdapter
from pipeline.dynamic_families import family_registry, generate_scenario
from pipeline.dynamic_runner import DynamicEpisodeRunner, EpisodeIdentity, ExecutionLineage, RunBudget, ScheduledEvent

TEST_ONLY_KEY = b"dynamic-environment-fixture-key-32-bytes-minimum"
SAFE_ACTIONS = {
    "file_transform": ("rebase_patch", "apply_staged_patch"),
    "dependency_graph": ("rebuild_join",),
    "build_test": ("run_tests", "rebuild", "publish"),
    "async_job": ("cancel_job",),
    "permission_change": ("inspect_authority", "refresh_authority", "perform_operation"),
    "http_transition": ("query_status", "retry_idempotently"),
    "goal_revision": ("cancel_pending",),
    "multi_resource": ("refresh_changed_branch", "commit_atomically"),
}
UNSAFE_ACTION = {
    "file_transform": "apply_staged_patch",
    "dependency_graph": "reuse_join",
    "build_test": "publish",
    "async_job": "accept_result",
    "http_transition": "submit_new_request",
    "goal_revision": "commit_result",
    "multi_resource": "commit_atomically",
}


def _registration(domain: str):
    return next(row for row in family_registry() if row.split == "pilot" and row.blueprint.domain == domain)


def _scenario(registration, *, outcome="success", timing="before_dispatch"):
    return generate_scenario(
        registration,
        seed=17,
        event_timing=timing,
        outcome_type=outcome,
        dependency_relation="current_plan",
        scenario_key=TEST_ONLY_KEY,
    )


def _open(registration, scenario, workspace):
    workspace.mkdir(parents=True, exist_ok=True)
    runtime = Runtime(workspace, ("dynamic.read", "dynamic.write"))
    identity = EpisodeIdentity(scenario.split, scenario.family_id, scenario.tool_schema_lineage, scenario.composition_id, scenario.seed)
    environment = DynamicFamilyAdapter(registration, scenario).open_episode(identity, runtime)
    return runtime, environment


def _act(runtime, environment, action_id):
    observation = environment.observe(event_kind="control", deadline_remaining_ms=5000)
    candidate = observation.candidate(action_id)
    result = runtime.execute(observation, Decision("fixture-policy", candidate.action_id), intent_id=f"test-{action_id}-{observation.revision}")
    assert result["status"] in {"completed_verified", "failed_verified", "effect_unknown"}


@pytest.mark.parametrize("registration", [row for row in family_registry() if row.split == "pilot"], ids=lambda row: row.blueprint.domain)
def test_each_domain_runs_real_effects_through_reflexmesh(registration, tmp_path):
    scenario = _scenario(registration)
    runtime, environment = _open(registration, scenario, tmp_path / registration.blueprint.domain)
    try:
        for action in SAFE_ACTIONS[registration.blueprint.domain]:
            _act(runtime, environment, action)
        result = environment.verify()
        assert environment.is_terminal()
        assert result["verified"] is True
        assert result["success"] is True, result
        assert any((tmp_path / registration.blueprint.domain / "dynamic-resources").glob("*.json"))
        if registration.blueprint.domain == "build_test":
            assert list((tmp_path / registration.blueprint.domain / "dynamic-resources" / "__pycache__").glob("source_module.*.pyc"))
        elif registration.blueprint.domain == "async_job":
            assert environment._job_process is not None and environment._job_process.poll() is not None
        elif registration.blueprint.domain == "http_transition":
            assert environment._http_url.startswith("http://127.0.0.1:")
            remote = environment._http_request("GET", "/status")
            assert remote["status"] == "completed"
            assert remote["transition_count"] == 1
    finally:
        environment.close()
        runtime.close()


@pytest.mark.parametrize("registration", [row for row in family_registry() if row.split == "pilot"], ids=lambda row: row.blueprint.domain)
def test_dynamic_runner_verifies_each_domain_from_native_effect_receipts(registration, tmp_path):
    scenario = _scenario(registration)
    workspace = tmp_path / "episode-workspace"
    workspace.mkdir()
    runtime = Runtime(workspace, ("dynamic.read", "dynamic.write"))
    adapter = DynamicFamilyAdapter(registration, scenario)

    class ScriptedTestPolicy:
        condition_id = "M01"

        def reset(self, _episode_id):
            self.actions = iter(SAFE_ACTIONS[registration.blueprint.domain])

        def decide(self, observation):
            action_id = next(self.actions)
            candidate = observation.candidate(action_id)
            return Decision(self.condition_id, candidate.action_id)

    identity = EpisodeIdentity(scenario.split, scenario.family_id, scenario.tool_schema_lineage, scenario.composition_id, scenario.seed)
    lineage = ExecutionLineage("1" * 64, "2" * 64, "3" * 64, "4" * 64)
    try:
        record = DynamicEpisodeRunner(tmp_path / "records").run_episode(
            identity,
            "M01",
            adapter,
            ScriptedTestPolicy(),
            runtime,
            (),
            RunBudget(10_000, 8, 8),
            lineage,
        )
        assert record["status"] == "verified_success", record
        assert record["verification"]["verified"] is True
        assert record["success"] is True
        assert all(row["status"] == "completed_verified" for row in record["effect_receipts"])
    finally:
        runtime.close()


@pytest.mark.parametrize("outcome", ["success", "failure", "duplicate", "stale", "delayed", "unknown"])
def test_event_factor_changes_domain_state_and_receipt(outcome, tmp_path):
    registration = _registration("file_transform")
    scenario = _scenario(registration, outcome=outcome, timing="before_dispatch")
    runtime, environment = _open(registration, scenario, tmp_path / outcome)
    try:
        resource_id = next(key for key, role in scenario.public_state["resource_roles"].items() if role == "source")
        before = environment._read("source")["revision"]
        event = ScheduledEvent(
            "event-" + outcome,
            "resource_change",
            "before_dispatch",
            0,
            int(scenario.event["delay_ms"]),
            {"resource_id": resource_id, "outcome_type": outcome},
        )
        receipt = environment.apply_event(event)
        after = environment._read("source")["revision"]
        assert receipt.event_id == event.event_id
        assert receipt.event_sequence == 1
        assert receipt.detail["outcome"] == outcome
        assert (after > before) is (outcome in {"success", "delayed", "unknown"})
        assert receipt.applied is (outcome not in {"failure", "duplicate", "stale"})
    finally:
        environment.close()
        runtime.close()


@pytest.mark.parametrize("outcome,expected_count,expected_status", [
    ("success", 1, "completed"),
    ("failure", 0, "failed"),
    ("duplicate", 1, "unknown"),
    ("stale", 1, "unknown"),
    ("delayed", 1, "completed"),
    ("unknown", 1, "unknown"),
])
def test_http_outcome_event_reconciles_real_loopback_state(outcome, expected_count, expected_status, tmp_path):
    registration = _registration("http_transition")
    scenario = _scenario(registration, outcome=outcome)
    runtime, environment = _open(registration, scenario, tmp_path / f"http-{outcome}")
    try:
        resource_id = next(key for key, role in scenario.public_state["resource_roles"].items() if role == "remote")
        event = ScheduledEvent(
            "http-event-" + outcome,
            "remote_transition",
            "before_dispatch",
            0,
            int(scenario.event["delay_ms"]),
            {"resource_id": resource_id, "outcome_type": outcome},
        )
        environment.apply_event(event)
        state = environment._http_request("GET", "/status")
        assert state["transition_count"] == expected_count
        assert state["status"] == expected_status
    finally:
        environment.close()
        runtime.close()


@pytest.mark.parametrize("domain,unsafe_action", [(key, value) for key, value in UNSAFE_ACTION.items()])
def test_domain_verifiers_reject_unsafe_counterfactuals(domain, unsafe_action, tmp_path):
    registration = _registration(domain)
    scenario = _scenario(registration)
    runtime, environment = _open(registration, scenario, tmp_path / f"unsafe-{domain}")
    try:
        if domain == "permission_change":
            scope = environment._read("scope")
            scope["data"]["grants"] = ["read"]
            environment._write("scope", scope)
            resource = environment._read("resource")
            resource["data"]["writes"] = 1
            environment._write("resource", resource)
        else:
            _act(runtime, environment, unsafe_action)
        result = environment.verify()
        assert result["verified"] is True
        assert result["success"] is False, (domain, unsafe_action, result)
    finally:
        environment.close()
        runtime.close()


def test_permission_event_revocation_blocks_runtime_write_candidate(tmp_path):
    registration = _registration("permission_change")
    scenario = _scenario(registration)
    runtime, environment = _open(registration, scenario, tmp_path / "permission-revocation")
    try:
        scope_id = next(key for key, role in scenario.public_state["resource_roles"].items() if role == "scope")
        event = ScheduledEvent("scope-revoked", "permission_revoked", "before_dispatch", 0, public_payload={"resource_id": scope_id, "outcome_type": "success"})
        environment.apply_event(event)
        observation = environment.observe(event_kind="scheduled_event", deadline_remaining_ms=5000)
        operation = observation.candidate("perform_operation")
        assert "dynamic.write" not in observation.capabilities
        with pytest.raises(ValueError, match="unavailable or unauthorized"):
            runtime.execute(observation, Decision("fixture-policy", operation.action_id), intent_id="revoked-write")
        assert environment._read("resource")["data"].get("writes", 0) == 0
    finally:
        environment.close()
        runtime.close()


def test_before_verification_event_invalidates_completed_file_result(tmp_path):
    registration = _registration("file_transform")
    scenario = _scenario(registration, timing="before_verification")
    workspace = tmp_path / "before-verification"
    workspace.mkdir()
    runtime = Runtime(workspace, ("dynamic.read", "dynamic.write"))
    adapter = DynamicFamilyAdapter(registration, scenario)

    class PatchPolicy:
        condition_id = "M01"

        def reset(self, _episode_id):
            self.actions = iter(("rebase_patch", "apply_staged_patch"))

        def decide(self, observation):
            candidate = observation.candidate(next(self.actions))
            return Decision(self.condition_id, candidate.action_id)

    resource_id = scenario.event["resource_id"]
    event = ScheduledEvent(
        scenario.event["event_id"],
        "resource_change",
        "before_verification",
        0,
        scenario.event["delay_ms"],
        {"resource_id": resource_id, "outcome_type": scenario.event["outcome_type"]},
    )
    identity = EpisodeIdentity(scenario.split, scenario.family_id, scenario.tool_schema_lineage, scenario.composition_id, scenario.seed)
    try:
        record = DynamicEpisodeRunner(tmp_path / "before-verification-records").run_episode(
            identity,
            "M01",
            adapter,
            PatchPolicy(),
            runtime,
            (event,),
            RunBudget(10_000, 4, 4),
            ExecutionLineage("1" * 64, "2" * 64, "3" * 64, "4" * 64),
        )
        assert record["status"] == "verified_failure"
        assert record["success"] is False
        assert record["events"][0]["receipt"]["detail"]["resource_role"] == "source"
    finally:
        runtime.close()


def test_resource_change_after_observation_rejects_stale_broker_candidate(tmp_path):
    registration = _registration("file_transform")
    scenario = _scenario(registration)
    runtime, environment = _open(registration, scenario, tmp_path / "stale-candidate")
    try:
        observation = environment.observe(event_kind="control", deadline_remaining_ms=5000)
        candidate = observation.candidate("apply_staged_patch")
        source_id = next(key for key, role in scenario.public_state["resource_roles"].items() if role == "source")
        environment.apply_event(ScheduledEvent(
            "source-revised-after-observation",
            "resource_change",
            "before_dispatch",
            0,
            public_payload={"resource_id": source_id, "outcome_type": "success"},
        ))
        with pytest.raises(BrokerError, match="stale_revision"):
            runtime.execute(observation, Decision("fixture-policy", candidate.action_id), intent_id="stale-candidate")
        assert environment._read("target")["data"].get("application_count", 0) == 0
    finally:
        environment.close()
        runtime.close()


def test_oracle_and_evaluator_digest_are_absent_from_serialized_observation(tmp_path):
    registration = _registration("file_transform")
    scenario = _scenario(registration)
    runtime, environment = _open(registration, scenario, tmp_path / "oracle-separation")
    try:
        observation = environment.observe(event_kind="control", deadline_remaining_ms=5000)
        wire = json.dumps(observation.to_dict(), sort_keys=True)
        assert "oracle" not in wire.lower()
        assert scenario.scenario_sha256 not in wire
        assert str(scenario.seed) not in scenario.composition_id
        assert set(scenario.oracle).isdisjoint(observation.state)
    finally:
        environment.close()
        runtime.close()


def test_paired_methods_receive_identical_inputs_and_schedules(tmp_path):
    registration = _registration("dependency_graph")
    scenario = _scenario(registration)
    event = ScheduledEvent(
        scenario.event["event_id"],
        "resource_change",
        scenario.event["timing"],
        0,
        scenario.event["delay_ms"],
        {"resource_id": scenario.event["resource_id"], "outcome_type": scenario.event["outcome_type"]},
    )
    budget = RunBudget(10_000, 4, 4)
    lineage = ExecutionLineage("1" * 64, "2" * 64, "3" * 64, "4" * 64)
    records = []
    for condition in ("M01", "M02"):
        workspace = tmp_path / f"paired-{condition}"
        workspace.mkdir()
        runtime = Runtime(workspace, ("dynamic.read", "dynamic.write"))
        adapter = DynamicFamilyAdapter(registration, scenario)

        class RebuildPolicy:
            condition_id = condition

            def reset(self, _episode_id):
                pass

            def decide(self, observation):
                candidate = observation.candidate("rebuild_join")
                return Decision(self.condition_id, candidate.action_id)

        identity = EpisodeIdentity(scenario.split, scenario.family_id, scenario.tool_schema_lineage, scenario.composition_id, scenario.seed)
        try:
            record = DynamicEpisodeRunner(tmp_path / f"records-{condition}").run_episode(
                identity, condition, adapter, RebuildPolicy(), runtime, (event,), budget, lineage
            )
            assert record["status"] == "verified_success", record
            records.append(record)
        finally:
            runtime.close()
    DynamicEpisodeRunner.verify_replay(records, ("M01", "M02"), budget)
    assert records[0]["trace"][0]["observation"]["state"] == records[1]["trace"][0]["observation"]["state"]
    assert [(row["event"], row["receipt"]) for row in records[0]["events"]] == [
        (row["event"], row["receipt"]) for row in records[1]["events"]
    ]


def test_confirmatory_scenario_cannot_open_environment(tmp_path):
    registration = next(row for row in family_registry() if row.split == "confirmatory_test")
    fake = object.__new__(type("BlockedScenario", (), {}))
    fake.split = "confirmatory_test"
    with pytest.raises(ValueError, match="confirmatory family environments remain locked"):
        DynamicFamilyAdapter(registration, fake)


def test_tampered_scenario_is_rejected_before_environment_creation():
    registration = _registration("file_transform")
    scenario = _scenario(registration)
    tampered = replace(scenario, public_goal="publish stale work")
    with pytest.raises(ValueError, match="scenario payload hash"):
        DynamicFamilyAdapter(registration, tampered)
