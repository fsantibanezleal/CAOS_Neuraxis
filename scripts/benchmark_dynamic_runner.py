"""Measure matched deterministic runner overhead and memory on a native file-effect fixture.

The fixture is an engineering workload, not a workflow family or research observation.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import math
import os
import platform
import statistics
import sys
import tempfile
import threading
import time
from importlib.metadata import version
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
sys.path.insert(0, str(ROOT))

from pipeline.dynamic_runner import (  # noqa: E402
    DynamicEpisodeRunner,
    EpisodeIdentity,
    ExecutionLineage,
    ProcessPolicyAdapter,
    RunBudget,
    _process_current_rss_bytes,
)
from reflexmesh.contracts import Decision, Observation  # noqa: E402
from reflexmesh.runtime import EffectReceipt, Runtime, ToolSpec  # noqa: E402


CONDITION_ID = "M01"
FAMILY_ID = "benchmark-family"
SCHEMA_ID = "benchmark-schema-v1"
POLICY_FACTORY = "scripts.dynamic_runner_benchmark_fixture:make_policy"
CONTENT = "controlled-native-write"
LINEAGE = ExecutionLineage(
    hashlib.sha256(b"benchmark-policy-v1").hexdigest(),
    hashlib.sha256(b"benchmark-family-v1").hexdigest(),
    hashlib.sha256(b"benchmark-environment-v1").hexdigest(),
    hashlib.sha256(b"benchmark-runtime-v1").hexdigest(),
)
BUDGET = RunBudget(30_000, 1, 1)


class FixtureFamily:
    family_id = FAMILY_ID
    tool_schema_lineage = SCHEMA_ID

    def __init__(self, workspace: Path, composition_id: str):
        self.workspace = workspace
        self.composition_id = composition_id
        self.output = workspace / "result.txt"

    def open_episode(self, _identity: EpisodeIdentity, runtime: Runtime):
        output = self.output

        def resources(_arguments):
            return {"file:result.txt": "write"}

        def execute(arguments, cancelled):
            if cancelled.is_set():
                return EffectReceipt("cancelled_verified", {"written": False})
            output.write_text(arguments["content"], encoding="utf-8")
            return EffectReceipt(
                "completed_verified",
                {"sha256": hashlib.sha256(output.read_bytes()).hexdigest()},
                ("file:result.txt",),
            )

        def fingerprint(_resource):
            if not output.exists():
                return "missing"
            return hashlib.sha256(output.read_bytes()).hexdigest()

        runtime.register(
            ToolSpec(
                "write_result",
                ("fixture.write",),
                lambda arguments: arguments,
                resources,
                execute,
                fingerprint,
                allow_write=True,
            )
        )
        return FixtureEnvironment(runtime, output)


class FixtureEnvironment:
    def __init__(self, runtime: Runtime, output: Path):
        self.runtime = runtime
        self.output = output

    def observe(self, *, event_kind: str, deadline_remaining_ms: float):
        candidate = self.runtime.candidate(
            "write_result", {"content": CONTENT}, action_id="write-result"
        )
        return Observation(
            event_id="benchmark-event",
            goal_id="write-one-file",
            revision=0,
            event_kind=event_kind,
            state={"ready": True},
            candidates=(candidate,),
            capabilities=("fixture.write",),
            deadline_remaining_ms=deadline_remaining_ms,
        )

    def is_terminal(self) -> bool:
        return self.output.exists()

    def verify(self) -> dict[str, bool]:
        valid = self.output.exists() and self.output.read_text(encoding="utf-8") == CONTENT
        return {"verified": True, "success": valid}

    def close(self) -> None:
        return None


class InlinePolicy:
    condition_id = CONDITION_ID

    def reset(self, _episode_id: str) -> None:
        return None

    def decide(self, observation: Observation) -> Decision:
        return Decision(self.condition_id, observation.candidates[0].action_id)


def percentile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(probability * len(ordered)) - 1)]


def run_trial(root: Path, index: int, mode: str, dimension: str, policy) -> dict[str, Any]:
    composition_id = f"engineering-{dimension}-{mode}-{index:04d}"
    workspace = root / mode / composition_id / "workspace"
    workspace.mkdir(parents=True)
    identity = EpisodeIdentity("train", FAMILY_ID, SCHEMA_ID, composition_id, index)
    started = time.perf_counter()
    with Runtime(workspace, ("fixture.write",)) as runtime:
        record = DynamicEpisodeRunner(root / mode / "evidence").run_episode(
            identity,
            CONDITION_ID,
            FixtureFamily(workspace, composition_id),
            policy,
            runtime,
            (),
            BUDGET,
            LINEAGE,
        )
    external_wall_ms = (time.perf_counter() - started) * 1000
    if record["status"] != "verified_success" or not DynamicEpisodeRunner.verify_record(record):
        raise RuntimeError(f"invalid {mode} fixture result: {record.get('failure')}")
    if record["effect_receipts"][0]["status"] != "completed_verified":
        raise RuntimeError(f"{mode} did not return a verified native effect receipt")
    return {
        "trial": index,
        "external_wall_ms": external_wall_ms,
        "runner_wall_ms": record["timing"]["wall_ms"],
        "runner_peak_rss_bytes": record["timing"]["peak_rss_bytes"],
        "worker_peak_rss_bytes": record["policy_worker_peak_rss_bytes"],
        "record_bytes": len(json.dumps(record, separators=(",", ":")).encode("utf-8")),
        "success": record["success"],
        "receipt_status": record["effect_receipts"][0]["status"],
        "decision": record["decisions"][0]["decision"],
    }


class ProcessTreeSampler:
    def __init__(self, interval_seconds: float = 0.01):
        self.interval_seconds = interval_seconds
        self.policies = []
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.peak_rss_bytes: int | None = None
        self.samples = 0
        self.thread = threading.Thread(target=self._sample_loop, daemon=True)

    def register(self, policy) -> None:
        with self.lock:
            self.policies.append(policy)

    def unregister(self, policy) -> None:
        with self.lock:
            if policy in self.policies:
                self.policies.remove(policy)

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        self.thread.join()

    def _sample_loop(self) -> None:
        while not self.stop_event.is_set():
            pids = [os.getpid()]
            with self.lock:
                pids.extend(
                    policy._process.pid
                    for policy in self.policies
                    if isinstance(policy, ProcessPolicyAdapter)
                    and policy._process is not None
                    and policy._process.is_alive()
                )
            rss_values = [_process_current_rss_bytes(pid) for pid in pids]
            if all(value is not None for value in rss_values):
                measured_total = sum(rss_values)
                self.peak_rss_bytes = max(self.peak_rss_bytes or 0, measured_total)
                self.samples += 1
            self.stop_event.wait(self.interval_seconds)


def summarize(rows: list[dict[str, Any]], process_tree_peak_rss_bytes: int) -> dict[str, Any]:
    wall = [row["external_wall_ms"] for row in rows]
    runner = [row["runner_wall_ms"] for row in rows]
    record = [row["record_bytes"] for row in rows]
    runner_rss = [row["runner_peak_rss_bytes"] for row in rows if row["runner_peak_rss_bytes"] is not None]
    worker_rss = [row["worker_peak_rss_bytes"] for row in rows if row["worker_peak_rss_bytes"] is not None]
    return {
        "n": len(rows),
        "external_wall_ms": {"p50": statistics.median(wall), "p95": percentile(wall, 0.95)},
        "runner_wall_ms": {"p50": statistics.median(runner), "p95": percentile(runner, 0.95)},
        "runner_peak_rss_bytes_max": max(runner_rss) if runner_rss else None,
        "sampled_process_tree_rss_bytes_max": process_tree_peak_rss_bytes,
        "worker_peak_rss_bytes": {
            "p50": statistics.median(worker_rss),
            "p95": percentile(worker_rss, 0.95),
        }
        if worker_rss
        else None,
        "record_bytes": {"p50": statistics.median(record), "max": max(record)},
        "verified_successes": sum(bool(row["success"]) for row in rows),
    }


def run_lane(root: Path, lane: int, mode: str, dimension: str, workers: int, count: int, sampler) -> list[dict[str, Any]]:
    policy = (
        InlinePolicy()
        if mode == "inline"
        else ProcessPolicyAdapter(
            CONDITION_ID,
            POLICY_FACTORY,
            factory_kwargs={"condition_id": CONDITION_ID},
            reuse_worker=True,
        )
    )
    sampler.register(policy)
    try:
        return [
            run_trial(root, index, mode, dimension, policy)
            for index in range(lane, count, workers)
        ]
    finally:
        sampler.unregister(policy)
        close = getattr(policy, "close", None)
        if callable(close):
            close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=12)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.trials < 4 or args.concurrency < 2:
        parser.error("--trials must be >= 4 and --concurrency must be >= 2")

    with tempfile.TemporaryDirectory(prefix="neuraxis-dynamic-runner-benchmark-") as temporary:
        root = Path(temporary)
        results: dict[str, Any] = {}
        samples: dict[str, dict[str, list[dict[str, Any]]]] = {"inline": {}, "process": {}}
        dimensions = [("serial", 1, args.trials + 2), ("concurrent", args.concurrency, args.trials)]
        for dimension, workers, count in dimensions:
            for mode in ("inline", "process"):
                sampler = ProcessTreeSampler()
                sampler.start()
                try:
                    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                        lane_rows = pool.map(
                            lambda lane: run_lane(root, lane, mode, dimension, workers, count, sampler),
                            range(workers),
                        )
                        rows = sorted(
                            (row for lane in lane_rows for row in lane),
                            key=lambda row: row["trial"],
                        )
                finally:
                    sampler.stop()
                samples[mode][dimension] = rows
                measured = [row for row in rows if dimension != "serial" or row["trial"] >= 2]
                results[f"{mode}_{dimension}"] = summarize(
                    measured, sampler.peak_rss_bytes
                )

        for dimension in ("serial", "concurrent"):
            inline = samples["inline"][dimension][2:] if dimension == "serial" else samples["inline"][dimension]
            process = samples["process"][dimension][2:] if dimension == "serial" else samples["process"][dimension]
            for left, right in zip(inline, process, strict=True):
                if left["decision"] != right["decision"] or left["receipt_status"] != right["receipt_status"]:
                    raise AssertionError("matched inline and process fixtures diverged in decision or native receipt")

        report = {
            "measurement": "engineering_fixture_only",
            "not_research_evidence": True,
            "date_utc": time.strftime("%Y-%m-%d", time.gmtime()),
            "platform": platform.platform(),
            "python": platform.python_version(),
            "reflexmesh": version("reflexmesh"),
            "processor": platform.processor() or platform.machine(),
            "logical_cpus": os.cpu_count(),
            "workload": {
                "actions_per_episode": 1,
                "effect": (
                    "native Reflexmesh broker admission plus one verified "
                    f"{len(CONTENT.encode('utf-8'))}-byte file write"
                ),
                "observation_limit_bytes": BUDGET.maximum_observation_bytes,
                "record_limit_bytes": 16 * 1024 * 1024,
                "policy": "deterministic first-candidate selection",
                "matched_conditions": ["inline", "spawned JSON IPC worker"],
                "concurrency_levels": [1, args.concurrency],
                "trials_per_condition_level": args.trials,
                "process_tree_rss_sampling_interval_ms": 10,
            },
            "worker_lifecycle": {
                "process_workers_per_condition_lane": 1,
                "fresh_policy_instance_on_each_episode_reset": True,
                "serial_warmup_episodes_excluded_from_summary": 2,
                "first_cold_process_episode_external_wall_ms": samples["process"]["serial"][0]["external_wall_ms"],
            },
            "results": results,
            "interpretation": (
                "Results describe only this one-action fixture. Four-way concurrent process measurements include cold "
                "worker startups. Sampled process-tree RSS is a 10 ms polling maximum and can miss brief spikes. "
                "These values do not predict multi-step family throughput or production capacity."
            ),
        }
        encoded = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(encoded, encoding="utf-8")
        print(encoded, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
