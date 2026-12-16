from __future__ import annotations

import os
import tempfile
from pathlib import Path

from scripts.benchmark_dynamic_environments import (
    BASE_SEED,
    DEPENDENCY_RELATIONS,
    EVENT_TIMINGS,
    OUTCOME_TYPES,
    ProcessTreeSampler,
    _receipt_digests,
    _runtime_digest,
    _source_hashes,
    family_registry,
    process_tree_pids,
    run_case,
    summarize,
)


def test_validation_workload_runs_through_runtime_and_keeps_receipts():
    registration = next(
        row for row in family_registry()
        if row.split == "validation" and row.blueprint.domain == "file_transform"
    )
    scratch_root = os.environ.get("NEURAXIS_TEMP_ROOT")
    assert scratch_root, "set NEURAXIS_TEMP_ROOT to the device data-root temp directory before running tests"
    scratch_path = Path(scratch_root)
    scratch_path.mkdir(parents=True, exist_ok=True)
    # Keep the total workspace path under the Windows MAX_PATH boundary even
    # when the caller supplies a deeply nested external temporary root.
    with tempfile.TemporaryDirectory(prefix="nx-", dir=scratch_path) as temporary:
        row = run_case(
            registration,
            (EVENT_TIMINGS[0], OUTCOME_TYPES[0], DEPENDENCY_RELATIONS[0]),
            BASE_SEED,
            Path(temporary),
            _source_hashes(),
            _runtime_digest(),
        )

    assert row["split"] == "validation"
    assert isinstance(row["status"], str) and row["status"]
    assert not row["success"] or row["verified"]
    assert row["event_count"] + len(row["event_errors"]) == 1
    assert row["process_tree_sample_count"] > 0
    assert row["workspace_file_count"] > 0
    assert len(row["record_sha256"]) == 64


def test_adversarial_workload_summary_keeps_failed_scenarios_in_counts():
    rows = [
        {
            "status": "verified_success",
            "verified": True,
            "success": True,
            "failure": None,
            "event_errors": [],
            "episode_wall_ms": 10.0,
            "family_environment_startup_ms": 2.0,
            "policy_ms": [1.0],
            "effect_ms": [4.0],
            "process_tree_peak_rss_bytes": 1024,
            "workspace_file_count": 2,
            "workspace_bytes": 100,
            "effect_receipts": [],
        },
        {
            "status": "policy_error",
            "verified": False,
            "success": False,
            "failure": {"phase": "policy", "type": "ValueError"},
            "event_errors": [{"phase": "event", "type": "RuntimeError"}],
            "episode_wall_ms": 20.0,
            "family_environment_startup_ms": 4.0,
            "policy_ms": [3.0],
            "effect_ms": [],
            "process_tree_peak_rss_bytes": 2048,
            "workspace_file_count": 3,
            "workspace_bytes": 200,
            "effect_receipts": [{"action_id": "rebuild", "error_type": "TimeoutExpired"}],
        },
    ]

    result = summarize(rows)

    assert result["scenario_count"] == 2
    assert result["verified_successes"] == 1
    assert result["unverified_or_execution_failures"] == 1
    assert result["statuses"] == {"policy_error": 1, "verified_success": 1}
    assert result["failures_by_phase_and_type"] == {
        "event:RuntimeError": 1,
        "policy:ValueError": 1,
    }
    assert result["effect_errors_by_action_and_type"] == {"rebuild:TimeoutExpired": 1}


def test_effect_receipt_summary_keeps_redacted_failure_class():
    result = _receipt_digests([{
        "status": "effect_unknown",
        "intent": {"action_id": "rebuild"},
        "outcome": {"evidence": {"error_type": "TimeoutExpired", "message": "D:/private/path"}},
    }])

    assert result[0]["status"] == "effect_unknown"
    assert result[0]["action_id"] == "rebuild"
    assert result[0]["error_type"] == "TimeoutExpired"
    assert "private" not in str(result)


def test_adversarial_process_tree_sampler_includes_its_process():
    sampler = ProcessTreeSampler()
    sampler._sample()
    assert sampler.samples == 1
    assert sampler.peak_rss_bytes > 0
    assert sampler.root_pid in process_tree_pids(sampler.root_pid)
