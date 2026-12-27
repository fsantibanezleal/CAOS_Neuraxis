"""Matched execution and hash-bound evidence for prospective dynamic tasks.

This is orchestration infrastructure, not an episode generator or evaluator.
Independently authored family adapters own their environment, events, and
oracle. Policies receive only Reflexmesh Observation values. Effects cross the
native Runtime.execute boundary. Test fixtures are engineering fixtures and
must never be exported as pilot or held-out evidence.

Python is selected for orchestration because effects, event waits, and JSON
validation dominate this workload; Reflexmesh retains native admission. The
runner records end-to-end latency and process high-water RSS for measurement.
Python callbacks are trusted code, not a hostile-code sandbox.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import logging
import multiprocessing
import os
import re
import sys
import threading
import time
import ctypes
try:
    import resource
except ImportError:  # Windows
    resource = None
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Protocol

from reflexmesh.contracts import Decision, Observation
from reflexmesh.pipeline import make_policy
from reflexmesh.runtime import Runtime
from .planfence import validate_frontier, validate_with_one_replan

SCHEMA_VERSION = "dynamic-episode-evidence/1.0.0"
MAX_RECORD_BYTES = 16 * 1024 * 1024


class PolicyStartupTimeout(TimeoutError):
    """Policy process startup or reconstruction exceeded the episode deadline."""


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def _safe_identifier(value: str, field_name: str) -> None:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", value):
        raise ValueError(f"{field_name} must be a path-safe identifier of at most 128 characters")


@dataclass(frozen=True)
class EpisodeIdentity:
    split: str
    family_id: str
    tool_schema_lineage: str
    composition_id: str
    seed: int

    def __post_init__(self) -> None:
        if self.split not in {"train", "validation", "pilot", "confirmatory_test"}:
            raise ValueError("unregistered episode split")
        for name, value in (("family_id", self.family_id), ("tool_schema_lineage", self.tool_schema_lineage), ("composition_id", self.composition_id)):
            _safe_identifier(value, name)
        if type(self.seed) is not int or self.seed < 0:
            raise ValueError("episode seed must be a nonnegative integer")


@dataclass(frozen=True)
class RunBudget:
    deadline_ms: int
    maximum_tool_calls: int
    maximum_policy_calls: int
    maximum_observation_bytes: int = 1_048_576

    def __post_init__(self) -> None:
        if any(type(v) is not int or v <= 0 for v in asdict(self).values()):
            raise ValueError("all run budgets must be positive integers")

    @property
    def budget_id(self) -> str:
        return digest(asdict(self))


@dataclass(frozen=True)
class ExecutionLineage:
    method_sha256: str
    family_sha256: str
    environment_sha256: str
    runtime_sha256: str
    checkpoint_sha256: str | None = None

    def __post_init__(self) -> None:
        for name, value in asdict(self).items():
            if value is None and name == "checkpoint_sha256":
                continue
            if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value):
                raise ValueError(f"{name} must be a lowercase SHA-256 digest")


@dataclass(frozen=True)
class ScheduledEvent:
    event_id: str
    kind: str
    timing: str
    action_index: int
    delay_ms: int = 0
    public_payload: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _safe_identifier(self.event_id, "event_id")
        _safe_identifier(self.kind, "event kind")
        if self.timing not in {"before_dispatch", "during_execution", "before_verification"}:
            raise ValueError("event timing is outside the preregistered factor levels")
        if type(self.action_index) is not int or self.action_index < 0:
            raise ValueError("event action index must be nonnegative")
        if type(self.delay_ms) is not int or self.delay_ms < 0:
            raise ValueError("event delay must be nonnegative")
        canonical_json(dict(self.public_payload))


@dataclass(frozen=True)
class EventReceipt:
    event_id: str
    applied: bool
    event_sequence: int
    observed_revision: int
    detail: Mapping[str, Any] = field(default_factory=dict)


class EpisodeEnvironment(Protocol):
    def observe(self, *, event_kind: str, deadline_remaining_ms: float) -> Observation: ...
    def apply_event(self, event: ScheduledEvent) -> EventReceipt: ...
    def is_terminal(self) -> bool: ...
    def verify(self) -> Mapping[str, Any]: ...
    def close(self) -> None: ...


class FamilyAdapter(Protocol):
    family_id: str
    tool_schema_lineage: str

    def open_episode(self, identity: EpisodeIdentity, runtime: Runtime) -> EpisodeEnvironment: ...


class PolicyAdapter(Protocol):
    condition_id: str

    def reset(self, episode_id: str) -> None: ...
    def decide(self, observation: Observation) -> Decision: ...


def _policy_worker(connection, factory_ref: str, factory_kwargs: dict[str, Any]) -> None:
    """Spawn target: the policy sees serialized observations, never environment state."""
    try:
        module_name, separator, attribute = factory_ref.partition(":")
        if not separator or not module_name or not attribute:
            raise ValueError("policy factory must use module:callable syntax")
        factory = getattr(importlib.import_module(module_name), attribute)
        policy = None
        while True:
            request = connection.recv()
            command = request.get("command")
            if command == "close":
                connection.send({"ok": True})
                break
            if command == "reset":
                policy = factory(**factory_kwargs)
                policy.reset(request["episode_id"])
                connection.send({"ok": True})
            elif command == "decide":
                if policy is None:
                    raise RuntimeError("policy worker must receive reset before decide")
                observation = Observation.from_dict(request["observation"])
                decision = policy.decide(observation)
                if not isinstance(decision, Decision):
                    raise TypeError("isolated policy must return a Reflexmesh Decision")
                connection.send({"ok": True, "decision": decision.to_dict()})
            else:
                raise ValueError("unknown policy-worker command")
    except EOFError:
        pass
    except BaseException as error:
        try:
            connection.send({"ok": False, "type": type(error).__name__, "message": str(error)[:2000]})
        except (BrokenPipeError, OSError):
            pass
    finally:
        connection.close()


class ProcessPolicyAdapter:
    """Stateful policy adapter in a spawned process with a JSON-only IPC boundary.

    Evaluator truth and family objects remain in the runner process and are never
    sent over the pipe. Spawn isolation protects process memory separation, but
    does not constrain filesystem or network access; use an OS sandbox for
    untrusted policy code.
    """

    def __init__(
        self,
        condition_id: str,
        factory_ref: str,
        *,
        factory_kwargs: Mapping[str, Any] | None = None,
        timeout_ms: int = 30_000,
        reuse_worker: bool = False,
    ):
        _safe_identifier(condition_id, "condition_id")
        if type(timeout_ms) is not int or timeout_ms <= 0:
            raise ValueError("policy worker timeout must be a positive integer")
        if not isinstance(factory_ref, str) or ":" not in factory_ref:
            raise ValueError("policy factory must use module:callable syntax")
        self.condition_id = condition_id
        self.factory_ref = factory_ref
        self.factory_kwargs = dict(factory_kwargs or {})
        canonical_json(self.factory_kwargs)
        self.timeout_ms = timeout_ms
        self.reuse_worker = reuse_worker
        self._process = None
        self._connection = None
        self.peak_worker_rss_bytes: int | None = None

    def reset(self, episode_id: str, *, timeout_ms: int | None = None) -> None:
        if not self.reuse_worker or self._process is None or not self._process.is_alive():
            self.close()
            context = multiprocessing.get_context("spawn")
            parent, child = context.Pipe(duplex=True)
            self._process = context.Process(target=_policy_worker, args=(child, self.factory_ref, self.factory_kwargs), daemon=True)
            self._process.start()
            child.close()
            self._connection = parent
        reset_timeout = self.timeout_ms if timeout_ms is None else min(self.timeout_ms, timeout_ms)
        self._request({"command": "reset", "episode_id": episode_id}, max(1, reset_timeout))
        self._sample_worker_memory()

    def reset_for_episode(self, episode_id: str, deadline_remaining_ms: float) -> None:
        """Include worker startup and fresh-policy construction in the episode deadline."""
        remaining = int(deadline_remaining_ms)
        if remaining <= 0:
            raise PolicyStartupTimeout("episode deadline expired before policy worker startup")
        try:
            self.reset(episode_id, timeout_ms=remaining)
        except TimeoutError as error:
            raise PolicyStartupTimeout(str(error)) from error

    def end_episode(self) -> None:
        """Close one-shot workers while retaining explicitly reusable processes."""
        if not self.reuse_worker:
            self.close()

    def decide(self, observation: Observation) -> Decision:
        if self._connection is None:
            raise RuntimeError("policy worker must be reset before use")
        timeout_ms = min(self.timeout_ms, max(1, int(observation.deadline_remaining_ms)))
        response = self._request({"command": "decide", "observation": observation.to_dict()}, timeout_ms)
        self._sample_worker_memory()
        return Decision(**response["decision"])

    def _sample_worker_memory(self) -> None:
        measured = _child_peak_rss_bytes(self._process)
        if measured is not None:
            self.peak_worker_rss_bytes = max(self.peak_worker_rss_bytes or 0, measured)

    def _request(self, payload: dict[str, Any], timeout_ms: int) -> dict[str, Any]:
        if self._connection is None:
            raise RuntimeError("policy worker is not running")
        self._connection.send(payload)
        if not self._connection.poll(timeout_ms / 1000):
            self.close()
            raise TimeoutError("isolated policy exceeded its per-call deadline")
        response = self._connection.recv()
        if not response.get("ok"):
            raise RuntimeError(f"isolated policy {response.get('type', 'Error')}: {response.get('message', '')}")
        return response

    def close(self) -> None:
        if self._connection is not None:
            try:
                self._connection.send({"command": "close"})
                self._connection.poll(0.25)
            except (BrokenPipeError, EOFError, OSError):
                pass
            self._connection.close()
            self._connection = None
        if self._process is not None:
            self._process.join(timeout=0.25)
            if self._process.is_alive():
                self._process.terminate()
                self._process.join(timeout=1)
            self._process = None


class ReflexmeshPolicyAdapter:
    """Adapt a released Reflexmesh method to the common dynamic-runner API."""

    def __init__(self, condition_id: str, method_id: str, checkpoint_dir: str | Path, planner=None, **options):
        _safe_identifier(condition_id, "condition_id")
        if method_id in {"M09", "M10", "M11", "M12", "M13"} and planner is None:
            raise ValueError(f"{method_id} requires a configured planner adapter")
        self.condition_id = condition_id
        self.method_id = method_id
        self._policy = make_policy(method_id, checkpoint_dir, planner=planner, **options)

    def reset(self, episode_id: str) -> None:
        self._policy.reset(episode_id)

    def decide(self, observation: Observation) -> Decision:
        decision = self._policy.predict(observation)
        return Decision(
            self.condition_id,
            decision.candidate_id,
            decision.mode,
            decision.confidence,
            decision.scores,
            decision.reason,
            decision.diagnostics,
        )


def build_reflexmesh_policy(
    *,
    condition_id: str,
    method_id: str,
    checkpoint_dir: str,
    planner_factory_ref: str | None = None,
    planner_kwargs: Mapping[str, Any] | None = None,
    method_options: Mapping[str, Any] | None = None,
) -> ReflexmeshPolicyAdapter:
    """Worker factory for the released Reflexmesh policy API.

    Optional planners are constructed inside the policy worker from an explicit
    module:callable reference so provider state never enters the evaluator.
    """
    planner = None
    if planner_factory_ref is not None:
        module_name, separator, attribute = planner_factory_ref.partition(":")
        if not separator or not module_name or not attribute:
            raise ValueError("planner factory must use module:callable syntax")
        planner = getattr(importlib.import_module(module_name), attribute)(**dict(planner_kwargs or {}))
    return ReflexmeshPolicyAdapter(
        condition_id,
        method_id,
        checkpoint_dir,
        planner=planner,
        **dict(method_options or {}),
    )


class PlanFenceReferenceAdapter:
    """Wrap a common policy with PlanFence frontier and one-replan validation.

    The family environment must expose planfence_context(observation, decision)
    returning plan, records, executor_heads, read_owner_heads, refresh, and
    replan callbacks. After refresh, it must expose replacement_observation.
    Incomplete contexts fail closed; no effect reaches Runtime.execute.
    """

    condition_id = "PLANFENCE_REFERENCE"

    def __init__(self, proposal_policy: PolicyAdapter):
        self.proposal_policy = proposal_policy
        self.environment = None
        self.last_observation = None
        self.last_policy_calls = 0

    def bind_environment(self, environment: EpisodeEnvironment) -> None:
        self.environment = environment

    def reset(self, episode_id: str) -> None:
        self.proposal_policy.reset(episode_id)

    def _blocked(self, reason: str, replans: int = 0) -> Decision:
        return Decision(self.condition_id, None, "stop", reason="planfence_blocked", diagnostics={"gate_reason": reason, "replans": replans})

    def decide(self, observation: Observation) -> Decision:
        self.last_observation = observation
        self.last_policy_calls = 1
        if self.environment is None or not callable(getattr(self.environment, "planfence_context", None)):
            return self._blocked("family has no PlanFence context")
        proposed = self.proposal_policy.decide(observation)
        if proposed.mode != "act":
            return Decision(self.condition_id, None, proposed.mode, proposed.confidence, proposed.scores, proposed.reason, proposed.diagnostics)
        try:
            context = self.environment.planfence_context(observation, proposed)
            gate = validate_with_one_replan(
                context["plan"], context["records"],
                executor_heads=context["executor_heads"],
                read_owner_heads=context["read_owner_heads"],
                refresh=context["refresh"],
                replan=context["replan"],
            )
            if not gate.admitted:
                return self._blocked(gate.reason, gate.replans)
            replans_used = gate.replans
            if gate.replans:
                refreshed = context.get("replacement_observation")
                if callable(refreshed):
                    refreshed = refreshed()
                if not isinstance(refreshed, Observation):
                    return self._blocked("one replan did not supply a refreshed observation", gate.replans)
                self.last_observation = refreshed
                proposed = self.proposal_policy.decide(refreshed)
                self.last_policy_calls += 1
                if proposed.mode != "act":
                    return self._blocked("refreshed policy abstained", gate.replans)
                context = self.environment.planfence_context(refreshed, proposed)
                owner_heads = context["read_owner_heads"](context["plan"].dependency_keys)
                gate = validate_frontier(
                    context["plan"], context["records"],
                    executor_heads=context["executor_heads"], owner_heads=owner_heads,
                )
                if not gate.admitted:
                    return self._blocked(gate.reason, 1)
            diagnostics = {**proposed.diagnostics, "planfence": {"admitted": True, "replans": replans_used, "frontier": dict(gate.frontier.versions)}}
            return Decision(self.condition_id, proposed.candidate_id, "act", proposed.confidence, proposed.scores, proposed.reason, diagnostics)
        except Exception as error:
            return self._blocked(f"context failure: {type(error).__name__}")


def _receipt_json(receipt: Mapping[str, Any]) -> dict[str, Any]:
    value = json.loads(canonical_json(dict(receipt)))
    if not isinstance(value, dict) or not isinstance(value.get("status"), str):
        raise ValueError("native runtime returned a malformed effect receipt")
    return value


def _peak_rss_bytes() -> int | None:
    if os.name == "nt":
        return _process_peak_rss_bytes(os.getpid())
    if resource is None:
        return None
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(usage if sys.platform == "darwin" else usage * 1024)


def _child_peak_rss_bytes(process) -> int | None:
    """Read a spawned policy worker's peak resident set without adding a dependency."""
    if process is None:
        return None
    return _process_peak_rss_bytes(process.pid)


def _process_peak_rss_bytes(pid: int | None) -> int | None:
    if pid is None:
        return None
    if os.name == "nt":
        memory = _windows_process_memory_bytes(pid)
        return memory[1] if memory else None
    if sys.platform.startswith("linux"):
        try:
            for line in Path(f"/proc/{pid}/status").read_text(encoding="ascii").splitlines():
                if line.startswith("VmHWM:"):
                    return int(line.split()[1]) * 1024
        except (OSError, ValueError, IndexError):
            return None
    return None


def _process_current_rss_bytes(pid: int | None) -> int | None:
    """Read current resident memory for sampled process-tree measurements."""
    if pid is None:
        return None
    if os.name == "nt":
        memory = _windows_process_memory_bytes(pid)
        return memory[0] if memory else None
    if sys.platform.startswith("linux"):
        try:
            for line in Path(f"/proc/{pid}/status").read_text(encoding="ascii").splitlines():
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) * 1024
        except (OSError, ValueError, IndexError):
            return None
    return None


def _windows_process_memory_bytes(pid: int) -> tuple[int, int] | None:
    class MemoryCounters(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel.CloseHandle.restype = ctypes.c_int
    handle = kernel.OpenProcess(0x0400 | 0x0010, False, pid)
    if not handle:
        return None
    counters = MemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    try:
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(MemoryCounters), ctypes.c_ulong]
        psapi.GetProcessMemoryInfo.restype = ctypes.c_int
        if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            return None
        return int(counters.WorkingSetSize), int(counters.PeakWorkingSetSize)
    finally:
        kernel.CloseHandle(handle)


class DynamicEpisodeRunner:
    """Execute one method episode and persist a replay-checkable record."""

    def __init__(self, output_dir: str | Path, *, maximum_record_bytes: int = MAX_RECORD_BYTES):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        if type(maximum_record_bytes) is not int or maximum_record_bytes <= 0:
            raise ValueError("maximum_record_bytes must be positive")
        self.maximum_record_bytes = maximum_record_bytes
        self._identities: set[tuple[str, str, str]] = set()

    def run_episode(
        self,
        identity: EpisodeIdentity,
        condition_id: str,
        family: FamilyAdapter,
        policy: PolicyAdapter,
        runtime: Runtime,
        events: Sequence[ScheduledEvent],
        budget: RunBudget,
        lineage: ExecutionLineage,
        *,
        exposure_recorder: Any | None = None,
        exposure_ids: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        if not condition_id or policy.condition_id != condition_id:
            raise ValueError("condition identity must match the policy adapter")
        _safe_identifier(condition_id, "condition_id")
        if (exposure_recorder is None) != (exposure_ids is None):
            raise ValueError("exposure_recorder and exposure_ids must be supplied together")
        if exposure_ids is not None and set(exposure_ids) != {"family_uuid", "episode_uuid"}:
            raise ValueError("exposure_ids must contain family_uuid and episode_uuid")
        if family.family_id != identity.family_id or family.tool_schema_lineage != identity.tool_schema_lineage:
            raise ValueError("family or tool-schema lineage differs from registered identity")
        key = (identity.family_id, identity.composition_id, condition_id)
        if key in self._identities:
            raise ValueError("duplicate family/composition episode identity")
        self._identities.add(key)
        if len({event.event_id for event in events}) != len(events):
            raise ValueError("event schedule contains duplicate event identifiers")
        schedule = tuple(sorted(events, key=lambda e: (e.action_index, e.timing, e.event_id)))
        schedule_sha256 = digest([asdict(event) for event in schedule])
        fired: set[str] = set()
        event_records: list[dict[str, Any]] = []
        event_errors: list[dict[str, str]] = []
        event_lock = threading.Lock()
        decisions: list[dict[str, Any]] = []
        effects: list[dict[str, Any]] = []
        trace: list[dict[str, Any]] = []
        counters = {"policy_calls": 0, "tool_calls": 0, "observation_bytes": 0}
        started = time.perf_counter()
        deadline = started + budget.deadline_ms / 1000
        status = "running"
        verification: dict[str, Any] = {"verified": False, "success": False, "reason": "not_run"}
        failure: dict[str, str] | None = None
        environment: EpisodeEnvironment | None = None
        exposure_started = False
        exposure_capture: dict[str, Any] | None = None

        def apply(event: ScheduledEvent) -> None:
            try:
                receipt = asdict(environment.apply_event(event))  # type: ignore[union-attr]
                applied_at_ms = (time.perf_counter() - started) * 1000
                with event_lock:
                    event_records.append({"event": asdict(event), "receipt": receipt, "applied_at_ms": applied_at_ms})
            except Exception as error:
                with event_lock:
                    event_errors.append({"event_id": event.event_id, "type": type(error).__name__, "message": str(error)[:1000]})
            finally:
                complete = getattr(environment, "complete_scheduled_execution_event", None)
                if callable(complete):
                    complete(event.event_id)

        try:
            reset_for_episode = getattr(policy, "reset_for_episode", None)
            if callable(reset_for_episode):
                reset_for_episode(identity.composition_id, max(0.0, (deadline - time.perf_counter()) * 1000))
            else:
                policy.reset(identity.composition_id)
            environment = family.open_episode(identity, runtime)
            if exposure_recorder is not None:
                begin_capture = getattr(environment, "begin_exposure_capture", None)
                if not callable(begin_capture):
                    raise TypeError("environment does not provide a trusted exposure source adapter")
                begin_capture(
                    exposure_recorder,
                    family_uuid=exposure_ids["family_uuid"],  # type: ignore[index]
                    episode_uuid=exposure_ids["episode_uuid"],  # type: ignore[index]
                    context=condition_id,
                )
                exposure_started = True
            bind_environment = getattr(policy, "bind_environment", None)
            if callable(bind_environment):
                if not isinstance(policy, PlanFenceReferenceAdapter):
                    raise TypeError("only the trusted PlanFence reference may receive evaluator context")
                bind_environment(environment)
            action_index = 0
            while not environment.is_terminal():
                if counters["tool_calls"] >= budget.maximum_tool_calls:
                    status = "tool_call_budget_exceeded"
                    break
                remaining_ms = max(0.0, (deadline - time.perf_counter()) * 1000)
                if remaining_ms <= 0:
                    status = "deadline_exceeded"
                    break
                due_before = [e for e in schedule if e.timing == "before_dispatch" and e.action_index == action_index and e.event_id not in fired]
                for event in due_before:
                    apply(event)
                    fired.add(event.event_id)
                observation = environment.observe(event_kind="scheduled_event" if due_before else "control", deadline_remaining_ms=remaining_ms)
                observation_wire = canonical_json(observation.to_dict())
                counters["observation_bytes"] += len(observation_wire)
                if len(observation_wire) > budget.maximum_observation_bytes:
                    status = "observation_budget_exceeded"
                    break
                if counters["policy_calls"] >= budget.maximum_policy_calls:
                    status = "policy_call_budget_exceeded"
                    break
                policy_started = time.perf_counter()
                try:
                    decision = policy.decide(observation)
                    if not isinstance(decision, Decision):
                        raise TypeError("policy must return a Reflexmesh Decision")
                    if decision.policy_id != condition_id:
                        raise ValueError("decision policy identity differs from registered condition")
                except Exception as error:
                    failure = {"phase": "policy", "type": type(error).__name__, "message": str(error)[:2000]}
                    status = "policy_error"
                    break
                policy_ms = (time.perf_counter() - policy_started) * 1000
                policy_call_count = getattr(policy, "last_policy_calls", 1)
                if type(policy_call_count) is not int or policy_call_count < 1:
                    raise ValueError("policy adapter reported an invalid policy-call count")
                counters["policy_calls"] += policy_call_count
                effective_observation = getattr(policy, "last_observation", observation)
                if isinstance(effective_observation, Observation) and effective_observation is not observation:
                    observation = effective_observation
                    observation_wire = canonical_json(observation.to_dict())
                    counters["observation_bytes"] += len(observation_wire)
                    if len(observation_wire) > budget.maximum_observation_bytes:
                        status = "observation_budget_exceeded"
                        break
                if counters["policy_calls"] > budget.maximum_policy_calls:
                    status = "policy_call_budget_exceeded"
                    break
                if decision.mode != "act":
                    decisions.append({"sequence": len(decisions), "observation_sha256": hashlib.sha256(observation_wire).hexdigest(), "decision": decision.to_dict(), "policy_ms": policy_ms, "effect_receipt_index": None})
                    status = "abstained"
                    break

                due_during = [e for e in schedule if e.timing == "during_execution" and e.action_index == action_index and e.event_id not in fired]
                threads = []
                execution_started = time.perf_counter()
                for event in due_during:
                    arm = getattr(environment, "arm_scheduled_execution_event", None)
                    wait_for_window = getattr(environment, "wait_for_scheduled_execution_window", None)
                    if callable(arm) and callable(wait_for_window):
                        arm(event, max(0.001, deadline - time.perf_counter()))

                    def fire(item: ScheduledEvent = event) -> None:
                        if callable(wait_for_window) and not wait_for_window(item.event_id, max(0.001, deadline - time.perf_counter())):
                            with event_lock:
                                event_errors.append({"event_id": item.event_id, "type": "TimeoutError", "message": "effect did not enter its scheduled event window"})
                            complete = getattr(environment, "complete_scheduled_execution_event", None)
                            if callable(complete):
                                complete(item.event_id)
                            return
                        apply(item)

                    thread = threading.Thread(target=fire, daemon=True)
                    thread.start()
                    threads.append(thread)
                    fired.add(event.event_id)
                try:
                    receipt = _receipt_json(runtime.execute(observation, decision, intent_id=f"{identity.composition_id}:{condition_id}:{action_index}"))
                except Exception as error:
                    failure = {"phase": "broker", "type": type(error).__name__, "message": str(error)[:2000]}
                    status = "broker_rejected"
                    receipt = {"status": "admission_rejected", "error_type": type(error).__name__}
                execution_ms = (time.perf_counter() - execution_started) * 1000
                execution_finished = time.perf_counter()
                execution_start_ms = (execution_started - started) * 1000
                execution_finish_ms = (execution_finished - started) * 1000
                counters["tool_calls"] += 1
                for thread in threads:
                    thread.join(timeout=max(0.0, deadline - time.perf_counter()))
                if any(thread.is_alive() for thread in threads):
                    failure = {"phase": "event", "type": "TimeoutError", "message": "scheduled event exceeded episode deadline"}
                    status = "event_timeout"
                if any(
                    record["event"]["timing"] == "during_execution"
                    and record["event"]["action_index"] == action_index
                    and not execution_start_ms <= record["applied_at_ms"] <= execution_finish_ms
                    for record in event_records
                ):
                    failure = {"phase": "schedule", "type": "EventOrderDrift", "message": "during_execution intervention was applied outside the native effect interval"}
                    status = "event_order_drift"
                effects.append(receipt)
                decisions.append({"sequence": len(decisions), "observation_sha256": hashlib.sha256(observation_wire).hexdigest(), "decision": decision.to_dict(), "policy_ms": policy_ms, "execution_ms": execution_ms, "execution_start_ms": execution_start_ms, "execution_finish_ms": execution_finish_ms, "effect_receipt_index": len(effects) - 1})
                trace.append({"action_index": action_index, "observation": json.loads(observation_wire), "decision": decision.to_dict(), "receipt": receipt})
                if status in {"broker_rejected", "event_timeout"}:
                    break
                if receipt["status"] not in {"completed", "completed_verified"}:
                    status = "effect_" + str(receipt["status"])
                    break
                action_index += 1
            if status == "running" and environment.is_terminal():
                status = "completed"

            due_final = [e for e in schedule if e.timing == "before_verification" and e.event_id not in fired]
            for event in due_final:
                apply(event)
                fired.add(event.event_id)
            missing_events = sorted(e.event_id for e in schedule if e.event_id not in fired)
            verification = dict(environment.verify())
            if missing_events:
                failure = {"phase": "schedule", "type": "MissingEvents", "message": ",".join(missing_events)}
                status = "missing_scheduled_events"
            if event_errors:
                status = "event_error"
            ordered_event_sequences = [row["receipt"].get("event_sequence") for row in sorted(event_records, key=lambda row: row["applied_at_ms"])]
            if len(ordered_event_sequences) != len(set(ordered_event_sequences)) or any(
                not isinstance(sequence, int) or sequence < 1 for sequence in ordered_event_sequences
            ):
                failure = {"phase": "schedule", "type": "EventOrderDrift", "message": "event receipt sequence is missing or duplicated"}
                status = "event_order_drift"
            receipts_verified = all(row.get("status") in {"completed", "completed_verified"} for row in effects)
            if status == "completed" and verification.get("verified") is True and verification.get("success") is True and receipts_verified and not missing_events and not event_errors:
                status = "verified_success"
            elif status == "completed" and verification.get("verified") is True:
                status = "verified_failure"
        except PolicyStartupTimeout as error:
            failure = {"phase": "policy_startup", "type": type(error).__name__, "message": str(error)[:2000]}
            status = "policy_startup_timeout"
        except Exception as error:
            failure = {"phase": "runner", "type": type(error).__name__, "message": str(error)[:2000]}
            status = "runner_error"
        finally:
            if environment is not None:
                try:
                    environment.close()
                except Exception as error:
                    failure = {"phase": "close", "type": type(error).__name__, "message": str(error)[:1000]}
                    status = "close_error"
            end_episode = getattr(policy, "end_episode", None)
            close_policy = getattr(policy, "close", None)
            finish_policy_episode = end_episode if callable(end_episode) else close_policy
            if callable(finish_policy_episode):
                try:
                    finish_policy_episode()
                except Exception as error:
                    failure = {"phase": "policy_close", "type": type(error).__name__, "message": str(error)[:1000]}
                    status = "policy_close_error"
            if exposure_started and environment is not None:
                finish_capture = getattr(environment, "finish_exposure_capture", None)
                try:
                    if not callable(finish_capture):
                        raise TypeError("environment lost its exposure finalizer")
                    if verification.get("verified") is True:
                        exposure_outcome = "completed_verified" if verification.get("success") is True else "failed_verified"
                    else:
                        exposure_outcome = status
                    exposure_capture = finish_capture(outcome_status=exposure_outcome)
                except Exception as error:
                    # Optional data capture must not change the task outcome.
                    exposure_capture = {"capture_error": type(error).__name__}
            if status == "verified_success" and time.perf_counter() > deadline:
                failure = {
                    "phase": "episode_deadline",
                    "type": "TimeoutError",
                    "message": "verified completion and cleanup exceeded the preregistered episode deadline",
                }
                status = "deadline_exceeded"

        payload: dict[str, Any] = {
            "schema": SCHEMA_VERSION,
            "record_kind": "engineering_run",
            "identity": asdict(identity),
            "condition_id": condition_id,
            "budget": asdict(budget),
            "budget_sha256": budget.budget_id,
            "schedule_sha256": schedule_sha256,
            "lineage": asdict(lineage),
            "status": status,
            "success": status == "verified_success",
            "verification": verification,
            "failure": failure,
            "events": sorted(event_records, key=lambda row: row["receipt"].get("event_sequence", 0)),
            "event_errors": event_errors,
            "decisions": decisions,
            "effect_receipts": effects,
            "trace": trace,
            "counters": counters,
            "timing": {"wall_ms": (time.perf_counter() - started) * 1000, "peak_rss_bytes": _peak_rss_bytes()},
            "policy_worker_peak_rss_bytes": getattr(policy, "peak_worker_rss_bytes", None),
        }
        payload["content_sha256"] = digest(payload)
        encoded = canonical_json(payload)
        if len(encoded) > self.maximum_record_bytes:
            raise ValueError("episode evidence exceeds configured record-size limit")
        output = self.output_dir / f"{identity.composition_id}--{condition_id}.json"
        if output.exists():
            raise FileExistsError(f"episode output already exists: {output.name}")
        output.write_bytes(encoded + b"\n")
        if exposure_capture is not None:
            sidecar: dict[str, Any] = {
                "schema": "synthetic-exposure-capture/1.0.0",
                "record_kind": "engineering_exposure",
                "capture_scope": "synthetic_engineering_only",
                "identity": asdict(identity),
                "condition_id": condition_id,
                "episode_content_sha256": payload["content_sha256"],
            }
            capture_fields = {
                "schema_version",
                "family_id",
                "episode_id",
                "context",
                "duration_ms",
                "event_count",
                "complete",
                "censor_reason",
                "source_schema_sha256",
                "event_stream_sha256",
                "instrumentation_errors",
                "capture_scope",
            }
            required_capture_fields = capture_fields - {"instrumentation_errors"}
            if (
                set(exposure_capture) - capture_fields
                or not required_capture_fields.issubset(exposure_capture)
                or exposure_capture.get("capture_scope") != "synthetic_engineering_only"
            ):
                sidecar["capture_error"] = exposure_capture.get("capture_error", "invalid_or_unsafe_capture_record")
            else:
                sidecar.update({key: value for key, value in exposure_capture.items() if key in capture_fields})
            sidecar["content_sha256"] = digest(sidecar)
            sidecar_path = output.with_name(output.stem + ".exposure.json")
            pending_path = sidecar_path.with_suffix(sidecar_path.suffix + ".pending")
            try:
                if sidecar_path.exists():
                    raise FileExistsError(f"exposure sidecar already exists: {sidecar_path.name}")
                pending_path.write_bytes(canonical_json(sidecar) + b"\n")
                os.replace(pending_path, sidecar_path)
            except Exception as error:
                try:
                    pending_path.unlink(missing_ok=True)
                except OSError:
                    pass
                # The hash-bound episode is authoritative. Optional exposure
                # instrumentation must not turn an executed, persisted episode
                # into an apparent runner failure or invite a duplicate retry.
                logging.getLogger(__name__).warning(
                    f"episode persisted, but optional exposure sidecar was not: {type(error).__name__}: {error}",
                )
        return payload

    @staticmethod
    def verify_record(record: Mapping[str, Any]) -> bool:
        if record.get("schema") != SCHEMA_VERSION or not isinstance(record.get("content_sha256"), str):
            return False
        unsigned = dict(record)
        expected = unsigned.pop("content_sha256")
        return digest(unsigned) == expected

    @staticmethod
    def verify_replay(records: Sequence[Mapping[str, Any]], expected_conditions: Sequence[str], budget: RunBudget) -> None:
        if len(records) != len(expected_conditions):
            raise ValueError("matched block is missing one or more method episode records")
        conditions = [record.get("condition_id") for record in records]
        if len(set(conditions)) != len(conditions) or set(conditions) != set(expected_conditions):
            raise ValueError("matched block contains duplicate or unexpected conditions")
        identities = [record.get("identity") for record in records]
        if any(identity != identities[0] for identity in identities[1:]):
            raise ValueError("matched block episode identities differ")
        if len({record.get("schedule_sha256") for record in records}) != 1:
            raise ValueError("matched block event schedules differ")
        family_runtime_lineage = {
            (record.get("lineage", {}).get("family_sha256"), record.get("lineage", {}).get("environment_sha256"), record.get("lineage", {}).get("runtime_sha256"))
            for record in records
        }
        if len(family_runtime_lineage) != 1:
            raise ValueError("matched block family, environment, or runtime lineage differs")
        if any(
            record.get("budget_sha256") != budget.budget_id
            or record.get("budget") != asdict(budget)
            for record in records
        ):
            raise ValueError("matched block budget differs across conditions")
        if any(not DynamicEpisodeRunner.verify_record(record) for record in records):
            raise ValueError("episode evidence content hash is invalid")
        for record in records:
            verification = record.get("verification")
            effects = record.get("effect_receipts")
            successful = record.get("status") == "verified_success"
            if (
                type(record.get("success")) is not bool
                or record.get("success") != successful
                or not isinstance(verification, dict)
                or type(verification.get("success")) is not bool
                or not isinstance(effects, list)
            ):
                raise ValueError("matched block has inconsistent success, verification, or effect receipts")
            if successful and (
                verification.get("verified") is not True
                or verification.get("success") is not True
                or not effects
                or any(
                    not isinstance(effect, dict)
                    or effect.get("status") != "completed_verified"
                    or not isinstance(effect.get("outcome"), dict)
                    or not isinstance(effect["outcome"].get("evidence"), dict)
                    or not effect["outcome"]["evidence"]
                    for effect in effects
                )
            ):
                raise ValueError("successful matched episode lacks independently verified effect receipts")


def load_record(path: str | Path) -> dict[str, Any]:
    data = Path(path).read_bytes()
    if len(data) > MAX_RECORD_BYTES + 1:
        raise ValueError("episode evidence exceeds maximum record size")
    record = json.loads(data)
    if not isinstance(record, dict) or not DynamicEpisodeRunner.verify_record(record):
        raise ValueError("episode evidence is malformed or its hash is invalid")
    return record
