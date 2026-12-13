from __future__ import annotations

import sys
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline.power import paired_binary_power_plan  # noqa: E402


def test_power_plan_is_deterministic_balanced_and_digestible():
    kwargs = dict(
        pilot_pairs=120,
        pilot_discordant=45,
        heldout_families=8,
        conditions=7,
        gpu_hours_per_condition_episode=0.0001,
        gpu_hour_cap=24,
    )
    plan = paired_binary_power_plan(**kwargs)
    assert plan == paired_binary_power_plan(**kwargs)
    assert plan.compositions_per_family >= 54
    assert plan.compositions_per_family % 54 == 0
    assert plan.estimated_gpu_hours == pytest.approx(
        8 * plan.compositions_per_family * 7 * 0.0001
    )
    assert plan.within_resource_cap is True
    assert plan.sha256() == paired_binary_power_plan(**kwargs).sha256()


@pytest.mark.parametrize(
    ("updates", "message"),
    [
        ({"pilot_pairs": 0}, "pilot_pairs"),
        ({"pilot_discordant": 121}, "pilot_discordant"),
        ({"heldout_families": 7}, "eight"),
        ({"alpha": 0.2}, "quantile"),
    ],
)
def test_power_plan_rejects_invalid_inputs(updates, message):
    args = dict(pilot_pairs=120, pilot_discordant=45, heldout_families=8, conditions=7)
    args.update(updates)
    with pytest.raises(ValueError, match=message):
        paired_binary_power_plan(**args)


def test_power_plan_blocks_incompatible_pilot_and_over_cap_runs():
    with pytest.raises(ValueError, match="below the target"):
        paired_binary_power_plan(
            pilot_pairs=10000,
            pilot_discordant=0,
            heldout_families=8,
            conditions=7,
        )
    plan = paired_binary_power_plan(
        pilot_pairs=120,
        pilot_discordant=45,
        heldout_families=8,
        conditions=7,
        gpu_hours_per_condition_episode=1,
        gpu_hour_cap=24,
    )
    assert plan.within_resource_cap is False


def test_adversarial_power_planner_cli_binds_receipt_to_all_protocol_conditions(tmp_path):
    pilot = [
        {
            "split": "pilot",
            "family_id": f"pilot-family-{index % 8}",
            "composition_id": f"pilot-composition-{index:03d}",
            "baseline_success": bool(index % 2),
            "candidate_success": bool((index + 1) % 2),
        }
        for index in range(120)
    ]
    pilot_path = tmp_path / "pilot-pairs.json"
    receipt_path = tmp_path / "power-calculation.json"
    pilot_path.write_text(json.dumps(pilot), encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "plan_paired_power.py"),
            str(pilot_path),
            "--output",
            str(receipt_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert receipt["plan"]["conditions"] == 7
    assert receipt["plan"]["heldout_families"] == 8
