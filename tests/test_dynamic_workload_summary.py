from __future__ import annotations

from scripts.benchmark_dynamic_environments import summarize


def test_summary_preserves_unavailable_startup_metrics_without_crashing():
    row = {
        "status": "runner_error",
        "success": False,
        "verified": False,
        "failure": {"phase": "runner", "type": "FileNotFoundError"},
        "event_errors": [],
        "effect_receipts": [],
        "episode_wall_ms": 1.0,
        "family_environment_startup_ms": None,
        "policy_ms": [],
        "effect_ms": [],
        "process_tree_peak_rss_bytes": 100,
        "workspace_file_count": 1,
        "workspace_bytes": 100,
    }

    summary = summarize([row])

    assert summary["scenario_count"] == 1
    assert summary["verified_successes"] == 0
    assert summary["environment_startup_ms"] is None
    assert summary["failures_by_phase_and_type"] == {"runner:FileNotFoundError": 1}
