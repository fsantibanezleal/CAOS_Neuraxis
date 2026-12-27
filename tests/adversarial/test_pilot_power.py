from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline.dynamic_control import protocol_digest  # noqa: E402
from pipeline.dynamic_families import family_registry, generate_scenario  # noqa: E402
from pipeline.dynamic_runner import SCHEMA_VERSION, RunBudget, digest  # noqa: E402
from pipeline.pilot_power import INVENTORY_SCHEMA, validate_pilot_inventory  # noqa: E402


def test_adversarial_pilot_power_rejects_unreplicated_inventory_before_reading_records(tmp_path):
    records_root = tmp_path / "records"
    records_root.mkdir()
    key_path = tmp_path / "scenario.key"
    key_path.write_bytes(b"p" * 32)
    inventory = {
        "schema": INVENTORY_SCHEMA,
        "protocol_sha256": protocol_digest(),
        "split": "pilot",
        "seed_start": 2000,
        "seed_replicates": 9,
        "scenario_key_sha256": hashlib.sha256(key_path.read_bytes()).hexdigest(),
        "baseline_condition_id": "M01",
        "candidate_condition_id": "M12_OUTCOME_AWARE",
        "validation_selection_sha256": "a" * 64,
        "validation_selection_receipt": {"path": "selection.json", "sha256": "b" * 64},
        "pairs": [],
    }
    inventory_path = tmp_path / "pilot-inventory.json"
    inventory_path.write_text(json.dumps(inventory), encoding="utf-8")

    with pytest.raises(ValueError, match="at least ten replicates"):
        validate_pilot_inventory(
            inventory_path, records_root=records_root, scenario_key_path=key_path,
            validation_inventory_path=inventory_path, validation_records_root=records_root,
            validation_scenario_key_path=key_path,
        )


def test_pilot_power_accepts_complete_hashed_matched_receipts_when_sources_replay(tmp_path, monkeypatch):
    key = b"r" * 32
    key_path = tmp_path / "scenario.key"
    key_path.write_bytes(key)
    records_root = tmp_path / "records"
    records_root.mkdir()
    registrations = tuple(row for row in family_registry() if row.split == "pilot")
    monkeypatch.setattr("pipeline.pilot_power.family_registry", lambda: registrations)

    def one_scenario(registration, *, seed_start, seed_replicates, scenario_key):
        assert seed_replicates == 10
        return (
            generate_scenario(
                registration,
                seed=seed_start,
                event_timing="before_dispatch",
                outcome_type="success",
                dependency_relation="current_plan",
                scenario_key=scenario_key,
            ),
        )

    monkeypatch.setattr("pipeline.pilot_power.factorial_scenarios", one_scenario)
    pairs = []
    budget = RunBudget(deadline_ms=1000, maximum_tool_calls=4, maximum_policy_calls=4)
    lineage = {
        "method_sha256": "1" * 64,
        "family_sha256": "2" * 64,
        "environment_sha256": "3" * 64,
        "runtime_sha256": "4" * 64,
        "checkpoint_sha256": None,
    }
    for registration in registrations:
        scenario = one_scenario(registration, seed_start=2100, seed_replicates=10, scenario_key=key)[0]
        refs = {}
        for field, condition_id in (("baseline_record", "M01"), ("candidate_record", "M12_OUTCOME_AWARE")):
            payload = {
                "schema": SCHEMA_VERSION,
                "record_kind": "engineering_run",
                "identity": {
                    "split": "pilot",
                    "family_id": scenario.family_id,
                    "tool_schema_lineage": scenario.tool_schema_lineage,
                    "composition_id": scenario.composition_id,
                    "seed": scenario.seed,
                },
                "condition_id": condition_id,
                "budget": {"deadline_ms": 1000, "maximum_tool_calls": 4, "maximum_policy_calls": 4, "maximum_observation_bytes": 1048576},
                "budget_sha256": budget.budget_id,
                "schedule_sha256": "5" * 64,
                "lineage": lineage,
                "status": "verified_success",
                "success": True,
                "verification": {"verified": True, "success": True},
                "effect_receipts": [{"status": "completed_verified", "outcome": {"evidence": {"receipt_id": condition_id}}}],
            }
            payload["content_sha256"] = digest(payload)
            name = f"{scenario.composition_id}--{condition_id}.json"
            record_path = records_root / name
            record_path.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
            refs[field] = {"path": name, "sha256": hashlib.sha256(record_path.read_bytes()).hexdigest()}
        pairs.append({
            "composition_id": scenario.composition_id,
            "scenario_sha256": scenario.scenario_sha256,
            "event_timing": scenario.event_timing,
            "outcome_type": scenario.outcome_type,
            "dependency_relation": scenario.dependency_relation,
            **refs,
        })
    selection_receipt = {
        "schema": "neuraxis.validation-selection-receipt.v1",
        "protocol_sha256": protocol_digest(),
        "inventory_sha256": "6" * 64,
        "evidence_sha256": "7" * 64,
        "split": "validation",
        "selected_baseline_condition_id": "M01",
        "selection_status": "selected",
    }
    selection_receipt["sha256"] = digest(selection_receipt)
    selection_path = records_root / "validation-selection.json"
    selection_path.write_text(json.dumps(selection_receipt, sort_keys=True), encoding="utf-8")
    monkeypatch.setattr("pipeline.pilot_power.select_validation_baseline", lambda *args, **kwargs: selection_receipt)
    inventory = {
        "schema": INVENTORY_SCHEMA,
        "protocol_sha256": protocol_digest(),
        "split": "pilot",
        "seed_start": 2100,
        "seed_replicates": 10,
        "scenario_key_sha256": hashlib.sha256(key).hexdigest(),
        "baseline_condition_id": "M01",
        "candidate_condition_id": "M12_OUTCOME_AWARE",
        "validation_selection_sha256": selection_receipt["sha256"],
        "validation_selection_receipt": {
            "path": selection_path.name,
            "sha256": hashlib.sha256(selection_path.read_bytes()).hexdigest(),
        },
        "pairs": pairs,
    }
    inventory_path = tmp_path / "pilot-inventory.json"
    inventory_path.write_text(json.dumps(inventory), encoding="utf-8")

    validated = validate_pilot_inventory(
        inventory_path, records_root=records_root, scenario_key_path=key_path,
        validation_inventory_path=inventory_path, validation_records_root=records_root,
        validation_scenario_key_path=key_path,
    )

    assert len(validated.rows) == 8
    assert validated.families == 8
    assert validated.baseline_condition_id == "M01"
    assert validated.candidate_condition_id == "M12_OUTCOME_AWARE"
    assert validated.validation_selection_sha256 == selection_receipt["sha256"]
