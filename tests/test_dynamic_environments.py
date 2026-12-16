from __future__ import annotations

import json
import threading
import time
from dataclasses import replace

import pytest
from reflexmesh.contracts import Decision
from reflexmesh._native import BrokerError
from reflexmesh.runtime import Runtime

from pipeline.dynamic_environments import DynamicFamilyAdapter
from pipeline.dynamic_families import family_registry, generate_scenario, validate_scenario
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


def _scheduled_event(scenario):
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
def test_family_actions_bind_only_declared_resource_reads_and_writes(registration, tmp_path):
    scenario = _scenario(registration)
    runtime, environment = _open(registration, scenario, tmp_path / registration.blueprint.domain)
    try:
        for action in scenario.public_actions:
            expected = {resource: "read" for resource in action["reads"]}
            expected.update({resource: "write" for resource in action["writes"]})
            assert environment._action_access[action["id"]] == expected
            assert environment._action_arguments[action["id"]]["resources"] == sorted(expected)
            assert scenario.public_state["resource_roles"].keys() >= expected.keys()
            unrelated = next(
                resource_id for resource_id, role in scenario.public_state["resource_roles"].items()
                if role == "unrelated_resource"
            )
            assert unrelated not in expected
    finally:
        environment.close()
        runtime.close()


def test_family_contract_rejects_missing_or_unregistered_read_sets():
    registration = _registration("file_transform")
    scenario = _scenario(registration)
    action = dict(scenario.public_actions[0])
    del action["reads"]
    with pytest.raises(ValueError, match="explicit resource reads"):
        validate_scenario(registration, replace(scenario, public_actions=(action, *scenario.public_actions[1:])))
    action = dict(scenario.public_actions[0])
    action["reads"] = ["not-a-registered-resource"]
    with pytest.raises(ValueError, match="unregistered resource"):
        validate_scenario(registration, replace(scenario, public_actions=(action, *scenario.public_actions[1:])))


def test_effect_handler_fails_closed_on_undeclared_resource_access(tmp_path):
    registration = _registration("file_transform")
    scenario = _scenario(registration)
    runtime, environment = _open(registration, scenario, tmp_path / "undeclared-read")
    try:
        patch_id = next(resource for resource, role in scenario.public_state["resource_roles"].items() if role == "patch")
        environment._action_access["rebase_patch"].pop(patch_id)
        with pytest.raises(PermissionError, match="undeclared read"):
            environment._execute("rebase_patch", threading.Event())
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


@pytest.mark.parametrize("registration", [row for row in family_registry() if row.split == "pilot"], ids=lambda row: row.blueprint.domain)
def test_adversarial_during_execution_event_is_applied_inside_each_domain_effect_window(registration, tmp_path):
    scenario = _scenario(registration, timing="during_execution")
    workspace = tmp_path / registration.blueprint.domain
    workspace.mkdir()
    runtime = Runtime(workspace, ("dynamic.read", "dynamic.write"))
    adapter = DynamicFamilyAdapter(registration, scenario)

    class ScriptedTestPolicy:
        condition_id = "M01"

        def reset(self, _episode_id):
            self.actions = iter(SAFE_ACTIONS[registration.blueprint.domain])

        def decide(self, observation):
            candidate = observation.candidate(next(self.actions))
            return Decision(self.condition_id, candidate.action_id)

    identity = EpisodeIdentity(scenario.split, scenario.family_id, scenario.tool_schema_lineage, scenario.composition_id, scenario.seed)
    try:
        record = DynamicEpisodeRunner(tmp_path / "records").run_episode(
            identity,
            "M01",
            adapter,
            ScriptedTestPolicy(),
            runtime,
            (_scheduled_event(scenario),),
            RunBudget(10_000, 8, 8),
            ExecutionLineage("1" * 64, "2" * 64, "3" * 64, "4" * 64),
        )
        assert record["events"] and record["event_errors"] == [], (
            record["status"],
            record["failure"],
            record["event_errors"],
            record["effect_receipts"],
        )
        event = record["events"][0]
        first_effect = next(row for row in record["decisions"] if row["effect_receipt_index"] == 0)
        assert first_effect["execution_start_ms"] <= event["applied_at_ms"] <= first_effect["execution_finish_ms"]
        assert record["status"] != "event_order_drift"
    finally:
        runtime.close()


@pytest.mark.parametrize("outcome", ["success", "failure", "duplicate", "stale", "delayed", "unknown"])
def test_event_factor_changes_domain_state_and_receipt(outcome, tmp_path):
    registration = _registration("file_transform")
    scenario = _scenario(registration, outcome=outcome, timing="before_dispatch")
    runtime, environment = _open(registration, scenario, tmp_path / outcome)
    try:
        before = environment._read("source")["revision"]
        event = _scheduled_event(scenario)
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


def test_opt_in_exposure_adapter_records_atomic_resource_revision_writes(tmp_path):
    class Recorder:
        def __init__(self):
            self.calls = []

        def begin(self, window_id, **kwargs):
            self.calls.append(("begin", window_id, kwargs))

        def observe_revision(self, window_id, **kwargs):
            self.calls.append(("revision", window_id, kwargs))

        def finish(self, window_id, **kwargs):
            self.calls.append(("finish", window_id, kwargs))
            return {"schema_version": "hazard-exposure/1.0.0", "complete": True}

    registration = _registration("file_transform")
    scenario = _scenario(registration, outcome="success", timing="before_dispatch")
    runtime, environment = _open(registration, scenario, tmp_path / "exposure")
    recorder = Recorder()
    try:
        window = environment.begin_exposure_capture(
            recorder,
            family_uuid="c26cf121-c78e-42b3-9b97-07e846e95a3e",
            episode_uuid="a3e8dcaf-769f-4955-a487-507b3ebc1b7c",
            context="M01",
        )
        role = "source"
        value = environment._read(role)
        value["data"]["probe"] = "engineering-only"
        environment._write(role, value)
        record = environment.finish_exposure_capture(outcome_status="completed_verified")
        revision_event = next(row for row in recorder.calls if row[0] == "revision")
        assert revision_event[1] == window
        assert revision_event[2]["source_id"] == "dynamic_resource_revisions"
        assert revision_event[2]["source_sequence"] == 1
        initial_revision = recorder.calls[0][2]["resources"][scenario.event["resource_id"]]
        assert revision_event[2]["revision"] == initial_revision + 1
        assert record["capture_scope"] == "synthetic_engineering_only"
        assert record["instrumentation_errors"] == []
    finally:
        environment.close()
        runtime.close()


def test_reflexmesh_exposure_recorder_accepts_the_real_simulator_revision_stream(tmp_path):
    from pipeline.dynamic_environments import new_dynamic_exposure_recorder

    class DeterministicClock:
        def __init__(self):
            self.now = 1_000_000_000

        def __call__(self):
            self.now += 1_000_000
            return self.now

    try:
        recorder = new_dynamic_exposure_recorder(clock_ns=DeterministicClock())
    except RuntimeError as error:
        pytest.skip(str(error))
    registration = _registration("file_transform")
    scenario = _scenario(registration, outcome="success", timing="before_dispatch")
    runtime, environment = _open(registration, scenario, tmp_path / "real-recorder")
    try:
        environment.begin_exposure_capture(
            recorder,
            family_uuid="c26cf121-c78e-42b3-9b97-07e846e95a3e",
            episode_uuid="a3e8dcaf-769f-4955-a487-507b3ebc1b7c",
            context="M01",
        )
        resource = environment._read("source")
        resource["data"]["probe"] = "synthetic"
        environment._write("source", resource)
        record = environment.finish_exposure_capture(outcome_status="completed_verified")
        assert record["complete"] is True, record
        assert record["event_count"] == 1
        assert record["source_schema_sha256"]
        assert record["capture_scope"] == "synthetic_engineering_only"
    finally:
        environment.close()
        runtime.close()


@pytest.mark.parametrize("registration", [row for row in family_registry() if row.split == "pilot"], ids=lambda row: row.blueprint.domain)
def test_preregistered_event_is_semantic_and_versioned_for_each_domain(registration, tmp_path):
    scenario = _scenario(registration)
    runtime, environment = _open(registration, scenario, tmp_path / registration.blueprint.domain)
    try:
        role = scenario.event["resource_role"]
        before = environment._read(role)
        receipt = environment.apply_event(_scheduled_event(scenario))
        after = environment._read(role)
        assert receipt.applied is True
        assert receipt.event_id == scenario.event["event_id"]
        assert receipt.detail["resource_role"] == role
        assert after["revision"] == before["revision"] + 1
        assert after["content_sha256"] != before["content_sha256"]
        assert after["data"]["external_event"] == scenario.event["event_id"]
        assert after["data"]["external_revision"] == after["revision"]
        if role == "scope":
            assert "write" not in after["data"]["grants"]
            assert "dynamic.write" not in runtime.snapshot()["state"]["capabilities"]
        elif role == "remote":
            remote = environment._http_request("GET", "/status")
            assert remote == {key: after["data"][key] for key in ("transition_count", "idempotency_keys", "status")}
        elif role in {"request", "goal"}:
            assert after["data"]["status"] == "revised"
        elif role == "job":
            assert after["data"]["status"] == "superseded"
        elif role == "tests":
            assert after["data"]["passed"] is False
            assert after["data"]["invalidated_by_event"] == scenario.event["event_id"]
        elif role == "plan":
            assert after["data"]["status"] == "stale"
    finally:
        environment.close()
        runtime.close()


def test_event_schedule_is_scenario_bound_and_single_application(tmp_path):
    registration = _registration("file_transform")
    scenario = _scenario(registration)
    runtime, environment = _open(registration, scenario, tmp_path / "event-contract")
    event = _scheduled_event(scenario)
    try:
        with pytest.raises(ValueError, match="hashed scenario intervention"):
            environment.apply_event(replace(event, kind="permission_revoked"))
        assert environment._events == []
        first = environment.apply_event(event)
        revision = environment._read(scenario.event["resource_role"])["revision"]
        with pytest.raises(ValueError, match="already been applied"):
            environment.apply_event(event)
        assert first.event_sequence == 1
        assert environment._event_sequence == 1
        assert environment._read(scenario.event["resource_role"])["revision"] == revision
    finally:
        environment.close()
        runtime.close()


@pytest.mark.parametrize("registration", [row for row in family_registry() if row.split == "pilot"], ids=lambda row: row.blueprint.domain)
def test_event_invalidates_observation_reading_the_changed_resource(registration, tmp_path):
    scenario = _scenario(registration)
    runtime, environment = _open(registration, scenario, tmp_path / registration.blueprint.domain)
    try:
        resource_id = scenario.event["resource_id"]
        action_id = next(
            action["id"]
            for action in scenario.public_actions
            if resource_id in environment._action_arguments[action["id"]]["resources"]
            and (registration.blueprint.domain != "permission_change" or not action["writes"])
        )
        observation = environment.observe(event_kind="control", deadline_remaining_ms=5000)
        candidate = observation.candidate(action_id)
        environment.apply_event(_scheduled_event(scenario))
        with pytest.raises(BrokerError, match="stale_revision"):
            runtime.execute(observation, Decision("fixture-policy", candidate.action_id), intent_id=f"stale-{registration.blueprint.domain}")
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
        event = _scheduled_event(scenario)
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
        event = _scheduled_event(scenario)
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

    event = _scheduled_event(scenario)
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
        environment.apply_event(_scheduled_event(scenario))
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
    event = _scheduled_event(scenario)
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
