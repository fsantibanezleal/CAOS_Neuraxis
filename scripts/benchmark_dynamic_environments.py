"""Measure all dynamic environment domains on a balanced validation workload.

The 54-cell grid is used only to characterize local engineering cost. The
script records native receipts and failures, but its deterministic workload
policy and validation split are not pilot or method-comparison evidence.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import itertools
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from reflexmesh.contracts import Decision  # noqa: E402
from reflexmesh.runtime import Runtime  # noqa: E402

from pipeline.dynamic_environments import DynamicFamilyAdapter  # noqa: E402
from pipeline.dynamic_families import (  # noqa: E402
    DEPENDENCY_RELATIONS,
    EVENT_TIMINGS,
    OUTCOME_TYPES,
    family_registry,
    generate_scenario,
)
from pipeline.dynamic_runner import (  # noqa: E402
    DynamicEpisodeRunner,
    EpisodeIdentity,
    ExecutionLineage,
    RunBudget,
    ScheduledEvent,
    _process_current_rss_bytes,
)


POLICY_ID = "DYN_WORKLOAD_FIXTURE"
CAPABILITIES = ("dynamic.read", "dynamic.write")
FACTORIAL = tuple(itertools.product(EVENT_TIMINGS, OUTCOME_TYPES, DEPENDENCY_RELATIONS))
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
DOMAIN_COMPONENTS = {
    "file_transform": ("workspace file reads and writes",),
    "dependency_graph": ("dependency graph file reads and writes",),
    "build_test": ("workspace files", "bounded source-check and py_compile subprocesses"),
    "async_job": ("workspace files", "request-bound child process start, poll and cancellation"),
    "permission_change": ("workspace files", "capability revalidation"),
    "http_transition": ("workspace files", "episode-owned loopback HTTP service"),
    "goal_revision": ("workspace files",),
    "multi_resource": ("workspace files", "multi-resource journal and atomic transition"),
}
SOURCE_FILES = (
    "scripts/benchmark_dynamic_environments.py",
    "data-pipeline/pipeline/dynamic_environments.py",
    "data-pipeline/pipeline/dynamic_families.py",
    "data-pipeline/pipeline/dynamic_runner.py",
)
BASE_SEED = 80000
RANDOMIZATION_SEED = 20261213
RUN_BUDGET = RunBudget(deadline_ms=30_000, maximum_tool_calls=12, maximum_policy_calls=12)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def percentile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise ValueError("percentiles require at least one observation")
    return ordered[max(0, min(len(ordered) - 1, int((probability * len(ordered) + 0.999999999)))) - 1]


class ScriptedWorkloadPolicy:
    """Select declared action IDs for load only; this is not a study method."""

    condition_id = POLICY_ID

    def __init__(self, domain: str):
        self.actions = SAFE_ACTIONS[domain]
        self.index = 0

    def reset(self, _episode_id: str) -> None:
        self.index = 0

    def decide(self, observation):
        preferred = self.actions[self.index] if self.index < len(self.actions) else None
        self.index += 1
        if preferred is not None:
            for candidate in observation.candidates:
                if candidate.action_id == preferred:
                    return Decision(self.condition_id, candidate.action_id)
        if observation.candidates:
            return Decision(self.condition_id, observation.candidates[0].action_id)
        return Decision(self.condition_id, None, "stop", reason="no_admissible_workload_action")


class TimedFamily:
    def __init__(self, adapter: DynamicFamilyAdapter):
        self.adapter = adapter
        self.family_id = adapter.family_id
        self.tool_schema_lineage = adapter.tool_schema_lineage
        self.open_ms: float | None = None

    def open_episode(self, identity: EpisodeIdentity, runtime: Runtime):
        started = time.perf_counter_ns()
        environment = self.adapter.open_episode(identity, runtime)
        self.open_ms = (time.perf_counter_ns() - started) / 1_000_000
        return environment


def _linux_process_tree(root_pid: int) -> set[int]:
    parents: dict[int, int] = {}
    try:
        process_dirs = Path("/proc").iterdir()
    except OSError:
        return {root_pid}
    for entry in process_dirs:
        if not entry.name.isdigit():
            continue
        try:
            fields = (entry / "stat").read_text(encoding="ascii").rsplit(") ", 1)[1].split()
            parents[int(entry.name)] = int(fields[1])
        except (OSError, ValueError, IndexError):
            continue
    descendants = {root_pid}
    while True:
        children = {pid for pid, parent in parents.items() if parent in descendants}
        expanded = descendants | children
        if expanded == descendants:
            return descendants
        descendants = expanded


def _windows_process_tree(root_pid: int) -> set[int]:
    from ctypes import wintypes

    class ProcessEntry32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry32W)]
    kernel.Process32FirstW.restype = wintypes.BOOL
    kernel.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry32W)]
    kernel.Process32NextW.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    snapshot = kernel.CreateToolhelp32Snapshot(0x00000002, 0)
    if snapshot == wintypes.HANDLE(-1).value:
        return {root_pid}
    parents: dict[int, int] = {}
    entry = ProcessEntry32W()
    entry.dwSize = ctypes.sizeof(entry)
    try:
        ok = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            parents[int(entry.th32ProcessID)] = int(entry.th32ParentProcessID)
            ok = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    descendants = {root_pid}
    while True:
        children = {pid for pid, parent in parents.items() if parent in descendants}
        expanded = descendants | children
        if expanded == descendants:
            return descendants
        descendants = expanded


def process_tree_pids(root_pid: int) -> set[int]:
    if os.name == "nt":
        return _windows_process_tree(root_pid)
    if sys.platform.startswith("linux"):
        return _linux_process_tree(root_pid)
    return {root_pid}


class ProcessTreeSampler:
    """Sample the benchmark and its descendants; brief spikes can be missed."""

    def __init__(self, interval_seconds: float = 0.01):
        self.interval_seconds = interval_seconds
        self.root_pid = os.getpid()
        self.stop_event = threading.Event()
        self.peak_rss_bytes = 0
        self.baseline_rss_bytes = 0
        self.maximum_process_count = 0
        self.samples = 0
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def _sample(self) -> None:
        pids = process_tree_pids(self.root_pid)
        values = [value for pid in pids if (value := _process_current_rss_bytes(pid)) is not None]
        if not values:
            return
        total = sum(values)
        if self.samples == 0:
            self.baseline_rss_bytes = total
        self.peak_rss_bytes = max(self.peak_rss_bytes, total)
        self.maximum_process_count = max(self.maximum_process_count, len(values))
        self.samples += 1

    def _loop(self) -> None:
        while not self.stop_event.is_set():
            self._sample()
            self.stop_event.wait(self.interval_seconds)
        self._sample()

    def start(self) -> None:
        self._sample()
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        self.thread.join()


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


def _workspace_cost(workspace: Path) -> tuple[int, int]:
    files = [path for path in workspace.rglob("*") if path.is_file()]
    return len(files), sum(path.stat().st_size for path in files)


def _receipt_digests(receipts: list[dict[str, Any]]) -> list[dict[str, str]]:
    result = []
    for receipt in receipts:
        entry = {
            "status": str(receipt.get("status", "unknown")),
            "receipt_sha256": sha256_bytes(canonical_bytes(receipt)),
        }
        intent = receipt.get("intent", {})
        outcome = receipt.get("outcome", {})
        evidence = outcome.get("evidence", {}) if isinstance(outcome, dict) else {}
        action_id = intent.get("action_id") if isinstance(intent, dict) else None
        if isinstance(action_id, str):
            entry["action_id"] = action_id
        if isinstance(evidence, dict):
            for name in ("error_type", "verification_error"):
                value = evidence.get(name)
                if isinstance(value, str):
                    entry["error_type"] = value
                    break
        result.append(entry)
    return result


def _runtime_digest() -> str:
    import reflexmesh._native as native_module
    import reflexmesh.runtime as runtime_module

    parts = [Path(runtime_module.__file__).read_bytes(), Path(native_module.__file__).read_bytes()]
    return sha256_bytes(b"\0".join(parts))


def _source_hashes() -> dict[str, str]:
    return {path: sha256_bytes((ROOT / path).read_bytes()) for path in SOURCE_FILES}


def _lineage(registration, domain: str, hashes: dict[str, str], runtime_sha256: str) -> ExecutionLineage:
    method = sha256_bytes(canonical_bytes({"policy": POLICY_ID, "actions": SAFE_ACTIONS[domain]}))
    return ExecutionLineage(method, registration.contract_sha256, hashes[SOURCE_FILES[1]], runtime_sha256)


def run_case(
    registration,
    factors: tuple[str, str, str],
    seed: int,
    output_root: Path,
    source_hashes: dict[str, str],
    runtime_sha256: str,
) -> dict[str, Any]:
    timing, outcome, relation = factors
    scenario = generate_scenario(
        registration,
        seed=seed,
        event_timing=timing,
        outcome_type=outcome,
        dependency_relation=relation,
    )
    identity = EpisodeIdentity(
        scenario.split, scenario.family_id, scenario.tool_schema_lineage,
        scenario.composition_id, scenario.seed,
    )
    workspace = output_root / "workspaces" / scenario.composition_id
    workspace.mkdir(parents=True, exist_ok=False)
    policy = ScriptedWorkloadPolicy(registration.blueprint.domain)
    family = TimedFamily(DynamicFamilyAdapter(registration, scenario))
    sampler = ProcessTreeSampler()
    sampler.start()
    runtime_started = time.perf_counter_ns()
    end_to_end_started = runtime_started
    runtime_startup_ms: float | None = None
    try:
        with Runtime(workspace, CAPABILITIES) as runtime:
            runtime_startup_ms = (time.perf_counter_ns() - runtime_started) / 1_000_000
            runner = DynamicEpisodeRunner(output_root / "records")
            record = runner.run_episode(
                identity,
                POLICY_ID,
                family,
                policy,
                runtime,
                (_scheduled_event(scenario),),
                RUN_BUDGET,
                _lineage(registration, registration.blueprint.domain, source_hashes, runtime_sha256),
            )
        end_to_end_wall_ms = (time.perf_counter_ns() - end_to_end_started) / 1_000_000
    finally:
        sampler.stop()

    if not DynamicEpisodeRunner.verify_record(record):
        raise RuntimeError("dynamic runner returned an invalid resource-benchmark receipt")

    record_path = output_root / "records" / f"{scenario.composition_id}--{POLICY_ID}.json"
    record_bytes = record_path.read_bytes()
    workspace_files, workspace_bytes = _workspace_cost(workspace)
    raw_failure = record.get("failure")
    failure = (
        {"phase": raw_failure.get("phase", "unknown"), "type": raw_failure.get("type", "unknown")}
        if isinstance(raw_failure, dict)
        else None
    )
    event_errors = [
        {"phase": "event", "type": error.get("type", "unknown")}
        for error in record.get("event_errors", [])
    ]
    return {
        "domain": registration.blueprint.domain,
        "split": scenario.split,
        "family_id": scenario.family_id,
        "composition_id": scenario.composition_id,
        "seed": seed,
        "scenario_sha256": scenario.scenario_sha256,
        "factors": {
            "event_timing": timing,
            "outcome_type": outcome,
            "dependency_relation": relation,
        },
        "workload_components": list(DOMAIN_COMPONENTS[registration.blueprint.domain]),
        "status": record["status"],
        "verified": bool(record.get("verification", {}).get("verified")),
        "success": bool(record.get("success")),
        "failure": failure,
        "action_count": len(record.get("effect_receipts", [])),
        "event_count": len(record.get("events", [])),
        "effect_receipts": _receipt_digests(record.get("effect_receipts", [])),
        "event_receipts": _receipt_digests([row.get("receipt", {}) for row in record.get("events", [])]),
        "event_errors": event_errors,
        "runtime_startup_ms": runtime_startup_ms,
        "family_environment_startup_ms": family.open_ms,
        "episode_wall_ms": record["timing"]["wall_ms"],
        "end_to_end_wall_ms": end_to_end_wall_ms,
        "policy_ms": [d.get("policy_ms", 0.0) for d in record.get("decisions", [])],
        "effect_ms": [d.get("execution_ms", 0.0) for d in record.get("decisions", [])],
        "process_tree_peak_rss_bytes": sampler.peak_rss_bytes or None,
        "process_tree_baseline_rss_bytes": sampler.baseline_rss_bytes or None,
        "process_tree_peak_delta_bytes": max(0, sampler.peak_rss_bytes - sampler.baseline_rss_bytes),
        "process_tree_peak_process_count": sampler.maximum_process_count,
        "process_tree_sample_count": sampler.samples,
        "workspace_file_count": workspace_files,
        "workspace_bytes": workspace_bytes,
        "record_bytes": len(record_bytes),
        "record_sha256": sha256_bytes(record_bytes),
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    statuses = Counter(row["status"] for row in rows)
    failures = Counter(
        f"{row['failure'].get('phase', 'unknown')}:{row['failure'].get('type', 'unknown')}"
        for row in rows
        if row.get("failure")
    )
    failures.update(
        f"{failure.get('phase', 'event')}:{failure.get('type', 'unknown')}"
        for row in rows
        for failure in row.get("event_errors", [])
    )
    failures.update(
        f"verification:{row['status']}"
        for row in rows
        if not row["success"] and not row.get("failure") and not row.get("event_errors")
    )
    effect_errors = Counter(
        f"{receipt.get('action_id', 'unknown_action')}:{receipt['error_type']}"
        for row in rows
        for receipt in row.get("effect_receipts", [])
        if receipt.get("error_type")
    )
    latencies = [float(row["episode_wall_ms"]) for row in rows]
    startup = [float(row["family_environment_startup_ms"]) for row in rows if row.get("family_environment_startup_ms") is not None]
    policy = [float(value) for row in rows for value in row["policy_ms"]]
    effect = [float(value) for row in rows for value in row["effect_ms"]]
    memory = [int(row["process_tree_peak_rss_bytes"]) for row in rows if row.get("process_tree_peak_rss_bytes") is not None]
    workspace_bytes = [int(row["workspace_bytes"]) for row in rows]
    workspace_files = [int(row["workspace_file_count"]) for row in rows]
    return {
        "scenario_count": len(rows),
        "verified_successes": sum(row["verified"] and row["success"] for row in rows),
        "verified_failures": sum(row["verified"] and not row["success"] for row in rows),
        "unverified_or_execution_failures": sum(not row["verified"] for row in rows),
        "statuses": dict(sorted(statuses.items())),
        "failures_by_phase_and_type": dict(sorted(failures.items())),
        "effect_errors_by_action_and_type": dict(sorted(effect_errors.items())),
        "episode_wall_ms": {"p50": statistics.median(latencies), "p95": percentile(latencies, 0.95), "max": max(latencies)},
        "environment_startup_ms": {"p50": statistics.median(startup), "p95": percentile(startup, 0.95), "max": max(startup)} if startup else None,
        "policy_decision_ms": {"p50": statistics.median(policy), "p95": percentile(policy, 0.95), "max": max(policy)} if policy else None,
        "native_effect_ms": {"p50": statistics.median(effect), "p95": percentile(effect, 0.95), "max": max(effect)} if effect else None,
        "sampled_process_tree_peak_rss_bytes": {"p50": statistics.median(memory), "p95": percentile(memory, 0.95), "max": max(memory)} if memory else None,
        "workspace_file_count": {"p50": statistics.median(workspace_files), "max": max(workspace_files)},
        "workspace_bytes": {"p50": statistics.median(workspace_bytes), "max": max(workspace_bytes)},
    }


def build_report(
    output_root: Path,
    base_seed: int = BASE_SEED,
    checkpoint_path: Path | None = None,
) -> dict[str, Any]:
    registrations = [row for row in family_registry() if row.split == "validation"]
    if len(registrations) != 8 or {row.blueprint.domain for row in registrations} != set(SAFE_ACTIONS):
        raise RuntimeError("resource benchmark requires exactly eight validation-domain registrations")
    source_hashes = _source_hashes()
    runtime_sha256 = _runtime_digest()
    randomizer = random.Random(RANDOMIZATION_SEED)
    all_rows: list[dict[str, Any]] = []
    by_domain_rows: dict[str, list[dict[str, Any]]] = {row.blueprint.domain: [] for row in registrations}
    execution_plan = [
        (registration, cell, base_seed + family_index, generate_scenario(
            registration,
            seed=base_seed + family_index,
            event_timing=cell[0],
            outcome_type=cell[1],
            dependency_relation=cell[2],
        ).composition_id)
        for family_index, registration in enumerate(sorted(registrations, key=lambda row: row.blueprint.domain))
        for cell in FACTORIAL
    ]
    randomizer.shuffle(execution_plan)
    checkpoint_metadata = {
        "schema_version": 2,
        "protocol_id": "NXR-DYN-RB-001",
        "base_seed": base_seed,
        "randomization_seed": RANDOMIZATION_SEED,
        "source_sha256": source_hashes,
        "native_runtime_sha256": runtime_sha256,
    }
    cached_rows: dict[str, dict[str, Any]] = {}
    checkpoint_metadata_path = checkpoint_path.with_suffix(checkpoint_path.suffix + ".meta.json") if checkpoint_path else None
    if checkpoint_path:
        checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        if checkpoint_path.exists():
            if not checkpoint_metadata_path or not checkpoint_metadata_path.exists():
                raise RuntimeError("workload checkpoint is missing its metadata; choose a new checkpoint path")
            if json.loads(checkpoint_metadata_path.read_text(encoding="utf-8")) != checkpoint_metadata:
                raise RuntimeError("workload checkpoint does not match the current source, runtime or seed")
            for line in checkpoint_path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                composition_id = row.get("composition_id")
                if composition_id in cached_rows:
                    raise RuntimeError("workload checkpoint contains duplicate scenario rows")
                cached_rows[composition_id] = row
        elif checkpoint_metadata_path and checkpoint_metadata_path.exists():
            raise RuntimeError("workload checkpoint metadata exists without its row file")
        else:
            temporary_metadata = checkpoint_metadata_path.with_suffix(checkpoint_metadata_path.suffix + ".pending")
            temporary_metadata.write_text(json.dumps(checkpoint_metadata, sort_keys=True, indent=2) + "\n", encoding="utf-8")
            temporary_metadata.replace(checkpoint_metadata_path)

    plan_ids = {composition_id for _, _, _, composition_id in execution_plan}
    if set(cached_rows) - plan_ids:
        raise RuntimeError("workload checkpoint contains rows outside the planned design")
    checkpoint_stream = checkpoint_path.open("a", encoding="utf-8") if checkpoint_path else None
    try:
        for index, (registration, cell, seed, composition_id) in enumerate(execution_plan, start=1):
            row = cached_rows.get(composition_id)
            if row is None:
                row = run_case(registration, cell, seed, output_root, source_hashes, runtime_sha256)
                if row["composition_id"] != composition_id:
                    raise RuntimeError("workload scenario identity changed during execution")
                if checkpoint_stream:
                    checkpoint_stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
                    checkpoint_stream.flush()
                    os.fsync(checkpoint_stream.fileno())
            if index % 12 == 0 or index == len(execution_plan):
                print(f"dynamic workload progress {index}/{len(execution_plan)}; domain={registration.blueprint.domain}", flush=True)
            by_domain_rows[registration.blueprint.domain].append(row)
            all_rows.append(row)
    finally:
        if checkpoint_stream:
            checkpoint_stream.close()
    by_domain = {
        domain: summarize(rows)
        for domain, rows in sorted(by_domain_rows.items())
    }

    git_revision = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout.strip()
    report: dict[str, Any] = {
        "schema_version": 1,
        "protocol_id": "NXR-DYN-RB-001",
        "measurement_kind": "local_engineering_resource_characterization",
        "is_pilot_evidence": False,
        "is_method_comparison": False,
        "date_utc": datetime.now(timezone.utc).date().isoformat(),
        "git_revision": git_revision,
        "platform": platform.platform(),
        "python": platform.python_version(),
        "reflexmesh": version("reflexmesh"),
        "processor": platform.processor() or platform.machine(),
        "logical_cpus": os.cpu_count(),
        "scenario_design": {
            "split": "validation",
            "families": len(registrations),
            "domains": sorted(by_domain),
            "event_timings": list(EVENT_TIMINGS),
            "outcome_types": list(OUTCOME_TYPES),
            "dependency_relations": list(DEPENDENCY_RELATIONS),
            "cells_per_domain": len(FACTORIAL),
            "seeds_per_domain": 1,
            "seed_start": base_seed,
            "randomization_seed": RANDOMIZATION_SEED,
            "selection_policy": "deterministic scripted workload selection; not a registered research method",
            "action_budget": RUN_BUDGET.maximum_tool_calls,
            "deadline_ms": RUN_BUDGET.deadline_ms,
        },
        "resource_measurement": {
            "process_tree_sampling_interval_ms": 10,
            "process_tree_memory_metric": "sum of sampled working sets for the benchmark process and descendants",
            "limitations": [
                "Polling can miss short-lived process memory spikes between samples.",
                "Process-tree RSS includes the preloaded Python runner baseline and is not incremental environment-only memory.",
                "Percentiles summarize this balanced, single-seed validation grid; they are not population estimates.",
                "Host-level contention is uncontrolled and is not measured; concurrent workstation activity can affect latency.",
                "Synthetic validation-family workloads do not establish external workload acceptance or production capacity.",
            ],
        },
        "source_sha256": source_hashes,
        "native_runtime_sha256": runtime_sha256,
        "summary_by_domain": by_domain,
        "runs": all_rows,
    }
    report["report_sha256"] = sha256_bytes(canonical_bytes(report))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs" / "evaluation" / "dynamic-environment-workload-baseline.json")
    parser.add_argument("--seed", type=int, default=BASE_SEED)
    parser.add_argument(
        "--scratch",
        type=Path,
        default=os.environ.get("NEURAXIS_TEMP_ROOT"),
        help="explicit scratch root (defaults to NEURAXIS_TEMP_ROOT; never uses the OS temp directory)",
    )
    parser.add_argument("--checkpoint", type=Path, help="persistent per-scenario checkpoint path under the configured data root")
    parser.add_argument("--resume", action="store_true", help="resume only when a matching checkpoint exists")
    args = parser.parse_args()
    if type(args.seed) is not int or args.seed < 0:
        parser.error("--seed must be a nonnegative integer")
    if args.scratch is None:
        parser.error("provide --scratch or set NEURAXIS_TEMP_ROOT to the device data-root temp directory")
    args.scratch.mkdir(parents=True, exist_ok=True)
    checkpoint = args.checkpoint or args.scratch / "neuraxis-dynamic-workload-checkpoint.jsonl"
    if checkpoint.exists() and not args.resume:
        parser.error("checkpoint exists; pass --resume or choose a different --checkpoint path")
    with tempfile.TemporaryDirectory(prefix="neuraxis-dynamic-workload-", dir=args.scratch) as temporary:
        report = build_report(Path(temporary), args.seed, checkpoint)
    encoded = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(encoded, encoding="utf-8")
    checkpoint.unlink(missing_ok=True)
    checkpoint.with_suffix(checkpoint.suffix + ".meta.json").unlink(missing_ok=True)
    print(json.dumps({
        "output": str(args.output),
        "report_sha256": report["report_sha256"],
        "scenario_count": len(report["runs"]),
        "domains": {domain: values["verified_successes"] for domain, values in report["summary_by_domain"].items()},
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
