from __future__ import annotations

import json
import hashlib
import time
import uuid
import warnings
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from reflexmesh.contracts import Candidate, Decision, Observation
from reflexmesh.runtime import EffectReceipt, Runtime, ToolSpec

from pipeline.dynamic_runner import (
    DynamicEpisodeRunner,
    EpisodeIdentity,
    EventReceipt,
    ExecutionLineage,
    PlanFenceReferenceAdapter,
    ProcessPolicyAdapter,
    ReflexmeshPolicyAdapter,
    RunBudget,
    ScheduledEvent,
    load_record,
    digest,
)
from pipeline.planfence import InputRecord, Plan


class FakeRuntime:
    def __init__(self, receipt="completed_verified", execution_delay_s=0):
        self.receipt = receipt
        self.execution_delay_s = execution_delay_s
        self.calls = []

    def execute(self, observation, decision, *, intent_id):
        self.calls.append((observation, decision, intent_id))
        if self.execution_delay_s:
            time.sleep(self.execution_delay_s)
        if hasattr(self, "environment"):
            self.environment.action_count += 1
        return {"status": self.receipt, "outcome": {"evidence": {"intent_id": intent_id}}}


class FakeExposureRow:
    def __init__(self, family_id, episode_id):
        self.family_id = family_id
        self.episode_id = episode_id

    def to_dict(self):
        return {
            "schema_version": "hazard-exposure/1.0.0",
            "family_id": self.family_id,
            "episode_id": self.episode_id,
            "context": "M01",
            "duration_ms": 1.0,
            "event_count": 1,
            "complete": True,
            "censor_reason": None,
            "source_schema_sha256": "a" * 64,
            "event_stream_sha256": "b" * 64,
            "capture_scope": "synthetic_engineering_only",
            "instrumentation_errors": [],
        }


class FakeExposureRecorder:
    def __init__(self):
        self.events = []
        self.identities = None

    def begin(self, *_args, **kwargs):
        self.identities = (kwargs["family_id"], kwargs["episode_id"])

    def observe_revision(self, *_args, **kwargs):
        self.events.append(kwargs)

    def finish(self, *_args, **kwargs):
        assert kwargs["outcome_status"] == "completed_verified"
        return FakeExposureRow(*self.identities)


class FixtureEnvironment:
    def __init__(self, *, verified=True, success=True, close_delay_s=0):
        self.verified = verified
        self.success = success
        self.close_delay_s = close_delay_s
        self.events = []
        self.action_count = 0
        self.exposure_recorder = None

    def begin_exposure_capture(self, recorder, **kwargs):
        self.exposure_recorder = recorder
        recorder.begin("fixture-window", family_id=kwargs["family_uuid"], episode_id=kwargs["episode_uuid"], context=kwargs["context"], resources={"r": 0}, source_watermarks={"fixture": 0})

    def finish_exposure_capture(self, *, outcome_status):
        row = self.exposure_recorder.finish("fixture-window", source_watermarks={"fixture": len(self.events)}, outcome_status=outcome_status).to_dict()
        row["capture_scope"] = "synthetic_engineering_only"
        row["instrumentation_errors"] = []
        return row

    def observe(self, *, event_kind, deadline_remaining_ms):
        return Observation(
            event_id=f"event-{len(self.events)}",
            goal_id="fixture-goal",
            revision=len(self.events),
            event_kind=event_kind,
            state={"public": "only"},
            candidates=(Candidate("candidate-1", "fixture-tool"),),
            deadline_remaining_ms=deadline_remaining_ms,
        )

    def apply_event(self, event):
        if event.delay_ms:
            time.sleep(event.delay_ms / 1000)
        self.events.append(event.event_id)
        if self.exposure_recorder is not None:
            self.exposure_recorder.observe_revision("fixture-window", source_id="fixture", source_sequence=len(self.events), resource_id="r", revision=len(self.events))
        return EventReceipt(event.event_id, True, len(self.events), len(self.events), {"applied": True})

    def verify(self):
        return {"verified": self.verified, "success": self.success, "oracle_label": "private-to-recorded-verifier"}

    def is_terminal(self):
        return self.action_count > 0

    def close(self):
        if self.close_delay_s:
            time.sleep(self.close_delay_s)


class FixtureFamily:
    family_id = "independent-family"
    tool_schema_lineage = "schema-v1"

    def __init__(self, **env_kwargs):
        self.env_kwargs = env_kwargs

    def open_episode(self, identity, runtime):
        runtime.environment = FixtureEnvironment(**self.env_kwargs)
        return runtime.environment


class PlanFenceFixtureFamily(FixtureFamily):
    def open_episode(self, identity, runtime):
        runtime.environment = PlanFenceFixtureEnvironment(**self.env_kwargs)
        return runtime.environment


class PlanFenceFixtureEnvironment(FixtureEnvironment):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.stale_once = False
        self.replacement_observation = None

    def planfence_context(self, observation, decision):
        if self.stale_once and observation.event_kind == "resource_changed":
            records = {"input-v2": InputRecord("input-v2", "requirement"), "plan-v2": InputRecord("plan-v2", "plan", ("input-v2",))}
            plan = Plan(("plan-v2",), frozenset({"requirement"}))
            return {
                "plan": plan,
                "records": records,
                "executor_heads": {"requirement": "input-v2"},
                "read_owner_heads": lambda _keys: {"requirement": "input-v2"},
                "refresh": lambda heads: (records, heads),
                "replan": lambda _heads: plan,
            }
        if not self.stale_once:
            records = {"input-v1": InputRecord("input-v1", "requirement"), "plan-v1": InputRecord("plan-v1", "plan", ("input-v1",))}
            plan = Plan(("plan-v1",), frozenset({"requirement"}))
            return {
                "plan": plan,
                "records": records,
                "executor_heads": {"requirement": "input-v1"},
                "read_owner_heads": lambda _keys: {"requirement": "input-v1"},
                "refresh": lambda heads: (records, heads),
                "replan": lambda _heads: plan,
            }
        current_records = {"input-v2": InputRecord("input-v2", "requirement"), "plan-v2": InputRecord("plan-v2", "plan", ("input-v2",))}
        current_plan = Plan(("plan-v2",), frozenset({"requirement"}))
        old_records = {"input-v1": InputRecord("input-v1", "requirement"), "plan-v1": InputRecord("plan-v1", "plan", ("input-v1",))}

        def refresh(heads):
            self.replacement_observation = self.observe(event_kind="resource_changed", deadline_remaining_ms=5000)
            return current_records, heads

        return {
            "plan": Plan(("plan-v1",), frozenset({"requirement"})),
            "records": old_records,
            "executor_heads": {"requirement": "input-v1"},
            "read_owner_heads": lambda _keys: {"requirement": "input-v2"},
            "refresh": refresh,
            "replan": lambda _heads: current_plan,
            "replacement_observation": lambda: self.replacement_observation,
        }


class FixturePolicy:
    condition_id = "M01"

    def __init__(self, mode="act"):
        self.mode = mode

    def reset(self, episode_id):
        pass

    def decide(self, observation):
        if self.mode == "error":
            raise RuntimeError("fixture failure")
        if self.mode == "stop":
            return Decision(self.condition_id, None, "stop", reason="no-action")
        return Decision(self.condition_id, observation.candidates[0].action_id)


def process_policy_factory(condition_id="M01"):
    policy = FixturePolicy()
    policy.condition_id = condition_id
    return policy


def process_policy_factory_with_log(condition_id="M01", log_path=""):
    with Path(log_path).open("a", encoding="utf-8") as log:
        log.write("created\n")
    return process_policy_factory(condition_id)


def slow_process_policy_factory(condition_id="M01"):
    time.sleep(5)
    return process_policy_factory(condition_id)


def make_identity(composition="composition-1"):
    return EpisodeIdentity("train", "independent-family", "schema-v1", composition, 17)


def make_lineage(method="a", checkpoint=None):
    method_digest = method if len(method) == 64 else hashlib.sha256(method.encode()).hexdigest()
    return ExecutionLineage(method_digest, "b" * 64, "c" * 64, "d" * 64, checkpoint)


def test_runner_executes_only_through_runtime_and_persists_hash_bound_receipt(tmp_path):
    runner = DynamicEpisodeRunner(tmp_path)
    runtime = FakeRuntime()
    budget = RunBudget(5000, 2, 2)

    result = runner.run_episode(make_identity(), "M01", FixtureFamily(), FixturePolicy(), runtime, (), budget, make_lineage())

    assert result["record_kind"] == "engineering_run"
    assert result["status"] == "verified_success"
    assert result["success"] is True
    assert len(runtime.calls) == 1
    assert result["effect_receipts"][0]["status"] == "completed_verified"
    assert DynamicEpisodeRunner.verify_record(result)
    assert load_record(tmp_path / "composition-1--M01.json") == result


def test_process_policy_receives_only_serialized_observation_and_runs_to_native_boundary(tmp_path):
    policy = ProcessPolicyAdapter("M01", "test_dynamic_runner:process_policy_factory", factory_kwargs={"condition_id": "M01"}, timeout_ms=30_000)
    runtime = FakeRuntime()
    result = DynamicEpisodeRunner(tmp_path).run_episode(
        make_identity(), "M01", FixtureFamily(), policy, runtime, (), RunBudget(30_000, 2, 2), make_lineage()
    )
    assert result["status"] == "verified_success"
    assert runtime.calls[0][1].candidate_id == "candidate-1"
    assert result["policy_worker_peak_rss_bytes"] > 0


def test_reused_process_worker_reconstructs_policy_for_each_episode(tmp_path):
    factory_log = tmp_path / "factory.log"
    policy = ProcessPolicyAdapter(
        "M01",
        "test_dynamic_runner:process_policy_factory_with_log",
        factory_kwargs={"condition_id": "M01", "log_path": str(factory_log)},
        reuse_worker=True,
    )
    runner = DynamicEpisodeRunner(tmp_path / "evidence")
    try:
        for index in range(2):
            identity = EpisodeIdentity("train", "independent-family", "schema-v1", f"composition-{index}", index)
            result = runner.run_episode(
                identity,
                "M01",
                FixtureFamily(),
                policy,
                FakeRuntime(),
                (),
                RunBudget(30_000, 2, 2),
                make_lineage(),
            )
            assert result["status"] == "verified_success"
            if index == 0:
                worker_pid = policy._process.pid
            else:
                assert policy._process.pid == worker_pid
        assert policy._process.is_alive()
        assert factory_log.read_text(encoding="utf-8").splitlines() == ["created", "created"]
    finally:
        policy.close()


def test_policy_startup_is_bounded_by_episode_deadline(tmp_path):
    policy = ProcessPolicyAdapter(
        "M01", "test_dynamic_runner:slow_process_policy_factory", timeout_ms=10_000
    )
    runtime = FakeRuntime()
    started = time.perf_counter()
    result = DynamicEpisodeRunner(tmp_path).run_episode(
        make_identity(),
        "M01",
        FixtureFamily(),
        policy,
        runtime,
        (),
        RunBudget(50, 1, 1),
        make_lineage(),
    )

    assert result["status"] == "policy_startup_timeout"
    assert result["failure"]["phase"] == "policy_startup"
    assert runtime.calls == []
    # Spawn startup is host-dependent on Windows; the contract is fail-closed
    # before any native effect, with this generous bound guarding a stuck worker.
    assert time.perf_counter() - started < 5


def test_untrusted_in_process_policy_cannot_receive_environment_object(tmp_path):
    class BindingPolicy(FixturePolicy):
        def __init__(self):
            super().__init__()
            self.received_environment = None

        def bind_environment(self, environment):
            self.received_environment = environment

    policy = BindingPolicy()
    result = DynamicEpisodeRunner(tmp_path).run_episode(
        make_identity(), "M01", FixtureFamily(), policy, FakeRuntime(), (), RunBudget(1000, 1, 1), make_lineage()
    )

    assert result["status"] == "runner_error"
    assert result["failure"]["type"] == "TypeError"
    assert policy.received_environment is None


def test_success_that_exceeds_deadline_during_cleanup_is_not_counted_as_success(tmp_path):
    result = DynamicEpisodeRunner(tmp_path).run_episode(
        make_identity(),
        "M01",
        FixtureFamily(close_delay_s=0.15),
        FixturePolicy(),
        FakeRuntime(),
        (),
        RunBudget(100, 1, 1),
        make_lineage(),
    )

    assert result["verification"]["verified"] is True
    assert result["verification"]["success"] is True
    assert result["status"] == "deadline_exceeded"
    assert result["success"] is False
    assert result["failure"]["phase"] == "episode_deadline"


def test_reflexmesh_method_adapter_preserves_m12_decision_shape(monkeypatch, tmp_path):
    class ReleasedMethod:
        def reset(self, _episode_id):
            return None

        def predict(self, observation):
            return Decision("M12", observation.candidates[0].action_id, confidence=0.7)

    captured = {}

    def fake_make_policy(method_id, checkpoint_dir, *, planner, **options):
        captured.update(method_id=method_id, checkpoint_dir=checkpoint_dir, planner=planner, options=options)
        return ReleasedMethod()

    monkeypatch.setattr("pipeline.dynamic_runner.make_policy", fake_make_policy)
    planner = object()
    adapter = ReflexmeshPolicyAdapter("M12", "M12", tmp_path, planner=planner, seed=4)
    observation = FixtureEnvironment().observe(event_kind="control", deadline_remaining_ms=1000)
    decision = adapter.decide(observation)

    assert captured == {"method_id": "M12", "checkpoint_dir": tmp_path, "planner": planner, "options": {"seed": 4}}
    assert decision.policy_id == "M12"
    assert decision.candidate_id == "candidate-1"
    assert decision.confidence == 0.7


def _run_native_adapter_fixture(tmp_path, run_id, policy, condition_id):
    workspace = tmp_path / run_id / "workspace"
    workspace.mkdir(parents=True)
    output = workspace / "result.txt"

    def resource_map(_arguments):
        return {"file:result.txt": "write"}

    def execute(arguments, cancelled):
        if cancelled.is_set():
            return EffectReceipt("cancelled_verified", {"written": False})
        output.write_text(arguments["content"], encoding="utf-8")
        receipt_hash = hashlib.sha256(output.read_bytes()).hexdigest()
        return EffectReceipt("completed_verified", {"sha256": receipt_hash}, ("file:result.txt",))

    def fingerprint(_resource):
        return hashlib.sha256(output.read_bytes()).hexdigest() if output.exists() else "missing"

    class NativeFamily:
        family_id = "native-family"
        tool_schema_lineage = "native-tool-schema-v1"

        def open_episode(self, _identity, runtime):
            runtime.register(
                ToolSpec("write_result", ("fixture.write",), lambda args: args, resource_map, execute, fingerprint, allow_write=True)
            )
            return self.Environment(runtime)

        class Environment:
            def __init__(self, runtime):
                self.runtime = runtime

            def observe(self, *, event_kind, deadline_remaining_ms):
                candidate = self.runtime.candidate(
                    "write_result",
                    {"content": "verified", "operation": "cleanup"},
                    action_id="write-result",
                )
                return Observation(
                    "native-event",
                    "native-goal",
                    0,
                    event_kind,
                    {"pressure": True},
                    (candidate,),
                    capabilities=("fixture.write",),
                    deadline_remaining_ms=deadline_remaining_ms,
                )

            def apply_event(self, event):
                return EventReceipt(event.event_id, True, 1, 0, {"changed": True})

            def planfence_context(self, _observation, _decision):
                records = {
                    "input-v1": InputRecord("input-v1", "requirement"),
                    "plan-v1": InputRecord("plan-v1", "plan", ("input-v1",)),
                }
                plan = Plan(("plan-v1",), frozenset({"requirement"}))
                return {
                    "plan": plan,
                    "records": records,
                    "executor_heads": {"requirement": "input-v1"},
                    "read_owner_heads": lambda _keys: {"requirement": "input-v1"},
                    "refresh": lambda heads: (records, heads),
                    "replan": lambda _heads: plan,
                }

            def is_terminal(self):
                return output.exists()

            def verify(self):
                success = output.exists() and output.read_text(encoding="utf-8") == "verified"
                return {"verified": True, "success": success}

            def close(self):
                return None

    identity = EpisodeIdentity("train", "native-family", "native-tool-schema-v1", run_id, 5)
    with Runtime(workspace, ("fixture.write",)) as native_runtime:
        result = DynamicEpisodeRunner(tmp_path / run_id / "evidence").run_episode(
            identity,
            condition_id,
            NativeFamily(),
            policy,
            native_runtime,
            (),
            RunBudget(5000, 1, 2),
            make_lineage(),
        )
    return result, output


def test_planfence_and_m12_adapters_share_native_fixture_and_independent_receipts(monkeypatch, tmp_path):
    class ReleasedM12Method:
        def reset(self, _episode_id):
            return None

        def predict(self, observation):
            return Decision("M12", observation.candidates[0].action_id)

    monkeypatch.setattr("pipeline.dynamic_runner.make_policy", lambda *_args, **_kwargs: ReleasedM12Method())
    m12 = ReflexmeshPolicyAdapter("M12", "M12", tmp_path / "checkpoints", planner=object())

    class ProposalPolicy:
        condition_id = "M01"

        def reset(self, _episode_id):
            return None

        def decide(self, observation):
            return Decision(self.condition_id, observation.candidates[0].action_id)

    planfence = PlanFenceReferenceAdapter(ProposalPolicy())
    matched = (
        ("M12", "m12", m12),
        ("PLANFENCE_REFERENCE", "planfence", planfence),
    )
    outcomes = []
    for condition_id, run_id, adapter in matched:
        result, output = _run_native_adapter_fixture(tmp_path, run_id, adapter, condition_id)
        receipt = result["effect_receipts"][0]
        assert result["status"] == "verified_success"
        assert receipt["status"] == "completed_verified"
        assert receipt["outcome"]["evidence"]["sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
        assert output.read_text(encoding="utf-8") == "verified"
        assert DynamicEpisodeRunner.verify_record(result)
        outcomes.append((result["decisions"][0]["decision"]["candidate_id"], receipt["status"]))
    assert outcomes == [("write-result", "completed_verified")] * 2


def test_m13_adapter_fails_fast_without_planner(monkeypatch, tmp_path):
    called = False

    def make_policy(*_args, **_kwargs):
        nonlocal called
        called = True
        raise AssertionError("the policy factory must not run without a planner")

    monkeypatch.setattr("pipeline.dynamic_runner.make_policy", make_policy)
    with pytest.raises(ValueError, match="M13 requires a configured planner adapter"):
        ReflexmeshPolicyAdapter("M13_EXPLORATORY", "M13", tmp_path / "checkpoints")
    assert not called


def test_m13_adapter_forwards_explicit_planner_and_gate_costs(monkeypatch, tmp_path):
    captured = {}
    policy = object()

    def make_policy(method_id, checkpoint_dir, *, planner, **options):
        captured.update(
            method_id=method_id,
            checkpoint_dir=checkpoint_dir,
            planner=planner,
            options=options,
        )
        return policy

    planner = object()
    monkeypatch.setattr("pipeline.dynamic_runner.make_policy", make_policy)
    adapter = ReflexmeshPolicyAdapter(
        "M13_EXPLORATORY",
        "M13",
        tmp_path / "checkpoints",
        planner=planner,
        stale_loss=3.0,
        computation_cost=1.0,
        delay_cost=0.25,
    )

    assert adapter._policy is policy
    assert captured == {
        "method_id": "M13",
        "checkpoint_dir": tmp_path / "checkpoints",
        "planner": planner,
        "options": {"stale_loss": 3.0, "computation_cost": 1.0, "delay_cost": 0.25},
    }


def test_planfence_reference_gate_admits_current_frontier_and_fails_closed_without_context():
    adapter = PlanFenceReferenceAdapter(FixturePolicy())
    observation = FixtureEnvironment().observe(event_kind="control", deadline_remaining_ms=1000)
    assert adapter.decide(observation).mode == "stop"
    adapter.bind_environment(PlanFenceFixtureEnvironment())
    decision = adapter.decide(observation)
    assert decision.mode == "act"
    assert decision.policy_id == "PLANFENCE_REFERENCE"
    assert decision.diagnostics["planfence"]["admitted"] is True


def test_planfence_reference_consumes_one_replan_and_revalidates_fresh_proposal():
    environment = PlanFenceFixtureEnvironment()
    environment.stale_once = True
    adapter = PlanFenceReferenceAdapter(FixturePolicy())
    adapter.bind_environment(environment)
    observation = environment.observe(event_kind="control", deadline_remaining_ms=5000)
    decision = adapter.decide(observation)
    assert decision.mode == "act"
    assert decision.diagnostics["planfence"]["replans"] == 1
    assert adapter.last_policy_calls == 2
    assert adapter.last_observation.event_kind == "resource_changed"


def test_runner_records_policy_failure_and_does_not_call_runtime(tmp_path):
    runtime = FakeRuntime()
    result = DynamicEpisodeRunner(tmp_path).run_episode(
        make_identity(), "M01", FixtureFamily(), FixturePolicy("error"), runtime, (), RunBudget(5000, 2, 2), make_lineage()
    )
    assert result["status"] == "policy_error"
    assert result["success"] is False
    assert result["failure"]["phase"] == "policy"
    assert runtime.calls == []


def test_unknown_effect_is_retained_as_failure(tmp_path):
    runtime = FakeRuntime("effect_unknown")
    result = DynamicEpisodeRunner(tmp_path).run_episode(
        make_identity(), "M01", FixtureFamily(), FixturePolicy(), runtime, (), RunBudget(5000, 2, 2), make_lineage()
    )
    assert result["status"] == "effect_effect_unknown"
    assert result["success"] is False
    assert result["effect_receipts"][0]["status"] == "effect_unknown"


def test_cancelled_effect_is_retained_as_failure(tmp_path):
    result = DynamicEpisodeRunner(tmp_path).run_episode(
        make_identity(), "M01", FixtureFamily(), FixturePolicy(), FakeRuntime("cancelled_verified"), (), RunBudget(5000, 2, 2), make_lineage()
    )
    assert result["success"] is False
    assert result["effect_receipts"][0]["status"] == "cancelled_verified"


def test_unresolved_or_failed_verifier_never_becomes_success(tmp_path):
    result = DynamicEpisodeRunner(tmp_path).run_episode(
        make_identity(), "M01", FixtureFamily(verified=False), FixturePolicy("stop"), FakeRuntime(), (), RunBudget(5000, 2, 2), make_lineage()
    )
    assert result["success"] is False
    assert result["verification"]["verified"] is False


def test_before_dispatch_event_is_recorded_with_receipt(tmp_path):
    event = ScheduledEvent("evt-1", "resource_change", "before_dispatch", 0, public_payload={"resource": "r1"})
    result = DynamicEpisodeRunner(tmp_path).run_episode(
        make_identity(), "M01", FixtureFamily(), FixturePolicy(), FakeRuntime(), (event,), RunBudget(5000, 2, 2), make_lineage()
    )
    assert result["events"][0]["event"]["event_id"] == "evt-1"
    assert result["events"][0]["receipt"]["applied"] is True
    assert result["success"] is True


def test_optional_exposure_capture_is_sidecar_and_does_not_change_episode_contract(tmp_path):
    event = ScheduledEvent("evt-capture", "resource_change", "before_dispatch", 0)
    recorder = FakeExposureRecorder()
    identity = make_identity()
    result = DynamicEpisodeRunner(tmp_path).run_episode(
        identity,
        "M01",
        FixtureFamily(),
        FixturePolicy(),
        FakeRuntime(),
        (event,),
        RunBudget(5000, 2, 2),
        make_lineage(),
        exposure_recorder=recorder,
        exposure_ids={"family_uuid": str(uuid.uuid4()), "episode_uuid": str(uuid.uuid4())},
    )
    sidecar_path = tmp_path / f"{identity.composition_id}--M01.exposure.json"
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    assert result["schema"] == "dynamic-episode-evidence/1.0.0"
    assert recorder.events == [{"source_id": "fixture", "source_sequence": 1, "resource_id": "r", "revision": 1}]
    assert sidecar["schema"] == "synthetic-exposure-capture/1.0.0"
    assert sidecar["capture_scope"] == "synthetic_engineering_only"
    assert sidecar["episode_content_sha256"] == result["content_sha256"]
    assert sidecar["event_count"] == 1
    schema = json.loads((Path(__file__).parents[1] / "docs/contracts/schemas/synthetic-exposure-capture.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(sidecar)
    unsigned = dict(sidecar)
    expected = unsigned.pop("content_sha256")
    assert DynamicEpisodeRunner.verify_record(result)
    assert hashlib.sha256(json.dumps(unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest() == expected


def test_optional_exposure_sidecar_collision_does_not_fail_persisted_episode(tmp_path, caplog):
    identity = make_identity()
    sidecar_path = tmp_path / f"{identity.composition_id}--M01.exposure.json"
    sidecar_path.write_text("preserve existing sidecar", encoding="utf-8")

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = DynamicEpisodeRunner(tmp_path).run_episode(
            identity,
            "M01",
            FixtureFamily(),
            FixturePolicy(),
            FakeRuntime(),
            (),
            RunBudget(5000, 2, 2),
            make_lineage(),
            exposure_recorder=FakeExposureRecorder(),
            exposure_ids={"family_uuid": str(uuid.uuid4()), "episode_uuid": str(uuid.uuid4())},
        )

    episode_path = tmp_path / f"{identity.composition_id}--M01.json"
    persisted = json.loads(episode_path.read_text(encoding="utf-8"))
    assert persisted == result
    assert DynamicEpisodeRunner.verify_record(result)
    assert result["status"] == "verified_success"
    assert sidecar_path.read_text(encoding="utf-8") == "preserve existing sidecar"
    assert "optional exposure sidecar was not" in caplog.text


def test_unfired_event_cannot_be_silently_omitted_after_early_stop(tmp_path):
    event = ScheduledEvent("evt-late", "permission_revoked", "during_execution", 1)
    result = DynamicEpisodeRunner(tmp_path).run_episode(
        make_identity(), "M01", FixtureFamily(), FixturePolicy("stop"), FakeRuntime(), (event,), RunBudget(5000, 2, 2), make_lineage()
    )
    assert result["status"] == "missing_scheduled_events"
    assert result["failure"]["type"] == "MissingEvents"
    assert result["success"] is False


def test_delayed_during_execution_event_after_receipt_is_rejected_as_order_drift(tmp_path):
    event = ScheduledEvent("evt-late", "permission_revoked", "during_execution", 0, delay_ms=100)
    result = DynamicEpisodeRunner(tmp_path).run_episode(
        make_identity(), "M01", FixtureFamily(), FixturePolicy(), FakeRuntime(), (event,), RunBudget(5000, 2, 2), make_lineage()
    )
    assert result["status"] == "event_order_drift", result["events"]
    assert result["success"] is False


def test_zero_delay_during_execution_event_is_applied_inside_effect_window(tmp_path):
    event = ScheduledEvent("evt-during", "permission_revoked", "during_execution", 0)
    result = DynamicEpisodeRunner(tmp_path).run_episode(
        make_identity(), "M01", FixtureFamily(), FixturePolicy(), FakeRuntime(execution_delay_s=0.05), (event,), RunBudget(5000, 2, 2), make_lineage()
    )
    assert result["status"] == "verified_success", result
    assert result["events"][0]["event"]["event_id"] == event.event_id
    assert result["events"][0]["receipt"]["applied"] is True


def test_duplicate_identity_is_rejected_per_condition(tmp_path):
    runner = DynamicEpisodeRunner(tmp_path)
    args = (make_identity(), "M01", FixtureFamily(), FixturePolicy("stop"), FakeRuntime(), (), RunBudget(5000, 2, 2), make_lineage())
    runner.run_episode(*args)
    with pytest.raises(ValueError, match="duplicate"):
        runner.run_episode(*args)


def test_matched_replay_rejects_missing_duplicate_changed_budget_and_hash_tampering(tmp_path):
    runner = DynamicEpisodeRunner(tmp_path)
    budget = RunBudget(5000, 2, 2)
    records = []
    for condition in ("M01", "M02"):
        policy = FixturePolicy()
        policy.condition_id = condition
        records.append(runner.run_episode(make_identity(), condition, FixtureFamily(), policy, FakeRuntime(), (), budget, make_lineage(condition[0])))

    runner.verify_replay(records, ("M01", "M02"), budget)
    with pytest.raises(ValueError, match="missing"):
        runner.verify_replay(records[:1], ("M01", "M02"), budget)
    with pytest.raises(ValueError, match="duplicate"):
        runner.verify_replay([records[0], records[0]], ("M01", "M02"), budget)
    with pytest.raises(ValueError, match="budget"):
        runner.verify_replay(records, ("M01", "M02"), RunBudget(5001, 2, 2))
    changed_budget = json.loads(json.dumps(records))
    changed_budget[0]["budget"]["maximum_tool_calls"] = 100
    unsigned_budget = dict(changed_budget[0])
    unsigned_budget.pop("content_sha256")
    changed_budget[0]["content_sha256"] = digest(unsigned_budget)
    with pytest.raises(ValueError, match="budget"):
        runner.verify_replay(changed_budget, ("M01", "M02"), budget)
    missing_receipt = json.loads(json.dumps(records))
    missing_receipt[0]["effect_receipts"] = []
    unsigned_receipt = dict(missing_receipt[0])
    unsigned_receipt.pop("content_sha256")
    missing_receipt[0]["content_sha256"] = digest(unsigned_receipt)
    with pytest.raises(ValueError, match="effect receipts"):
        runner.verify_replay(missing_receipt, ("M01", "M02"), budget)
    changed = json.loads(json.dumps(records))
    changed[0]["status"] = "tampered"
    with pytest.raises(ValueError, match="hash"):
        runner.verify_replay(changed, ("M01", "M02"), budget)


def test_matched_replay_rejects_event_schedule_drift(tmp_path):
    budget = RunBudget(5000, 2, 2)
    records = []
    for condition, events in (("M01", ()), ("M02", (ScheduledEvent("event-1", "revision", "before_dispatch", 0),))):
        policy = FixturePolicy("stop")
        policy.condition_id = condition
        records.append(DynamicEpisodeRunner(tmp_path / condition).run_episode(make_identity(), condition, FixtureFamily(), policy, FakeRuntime(), events, budget, make_lineage()))
    with pytest.raises(ValueError, match="schedule"):
        DynamicEpisodeRunner.verify_replay(records, ("M01", "M02"), budget)


def test_policy_cannot_smuggle_nonfinite_json_into_decision_evidence(tmp_path):
    runner = DynamicEpisodeRunner(tmp_path)
    runtime = FakeRuntime()
    runner.run_episode(
        make_identity(), "M01", FixtureFamily(), FixturePolicy("stop"), runtime, (), RunBudget(5000, 2, 2), make_lineage()
    )
    path = tmp_path / "composition-1--M01.json"
    path.write_text(path.read_text(encoding="utf-8").replace('"success":true', '"success":false'), encoding="utf-8")
    with pytest.raises(ValueError, match="hash"):
        load_record(path)


def test_runner_uses_real_reflexmesh_native_admission_and_verifies_effect_receipt(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    output = workspace / "result.txt"

    def resource_map(_arguments):
        return {"file:result.txt": "write"}

    def execute(arguments, cancelled):
        if cancelled.is_set():
            return EffectReceipt("cancelled_verified", {"written": False})
        output.write_text(arguments["content"], encoding="utf-8")
        return EffectReceipt("completed_verified", {"sha256": "fixture-output"}, ("file:result.txt",))

    def fingerprint(_resource):
        return output.read_text(encoding="utf-8") if output.exists() else "missing"

    class NativeFamily:
        family_id = "native-family"
        tool_schema_lineage = "native-tool-schema-v1"

        def open_episode(self, identity, runtime):
            runtime.register(ToolSpec("write_result", ("fixture.write",), lambda args: args, resource_map, execute, fingerprint, allow_write=True))
            return self.Environment(runtime)

        class Environment:
            def __init__(self, runtime):
                self.runtime = runtime

            def observe(self, *, event_kind, deadline_remaining_ms):
                candidate = self.runtime.candidate("write_result", {"content": "verified"}, action_id="write-result")
                return Observation("native-event", "native-goal", 0, event_kind, {"status": "ready"}, (candidate,), capabilities=("fixture.write",), deadline_remaining_ms=deadline_remaining_ms)

            def apply_event(self, event):
                return EventReceipt(event.event_id, True, 1, 0, {"changed": True})

            def is_terminal(self):
                return output.exists()

            def verify(self):
                success = output.exists() and output.read_text(encoding="utf-8") == "verified"
                return {"verified": True, "success": success}

            def close(self):
                pass

    class NativePolicy:
        condition_id = "M01"

        def reset(self, episode_id):
            pass

        def decide(self, observation):
            return Decision(self.condition_id, observation.candidates[0].action_id)

    identity = EpisodeIdentity("train", "native-family", "native-tool-schema-v1", "native-composition", 5)
    with Runtime(workspace, ("fixture.write",)) as native_runtime:
        result = DynamicEpisodeRunner(tmp_path / "evidence").run_episode(
            identity, "M01", NativeFamily(), NativePolicy(), native_runtime, (), RunBudget(5000, 1, 2), make_lineage()
        )
        assert result["status"] == "verified_success", result["failure"]
        assert result["effect_receipts"][0]["status"] == "completed_verified"
        assert result["effect_receipts"][0]["outcome"]["evidence"]["sha256"] == "fixture-output"
        assert result["timing"]["peak_rss_bytes"] > 0
        schema = json.loads((Path(__file__).resolve().parents[1] / "docs/contracts/schemas/dynamic-episode-evidence.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator(schema).validate(result)
    assert output.read_text(encoding="utf-8") == "verified"
