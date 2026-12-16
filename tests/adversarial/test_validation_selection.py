from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline import validation_selection as selection  # noqa: E402
from pipeline.dynamic_control import CONDITIONS, protocol_digest  # noqa: E402
from pipeline.dynamic_runner import RunBudget, digest  # noqa: E402


def _write(path: Path, value: object) -> tuple[str, bytes]:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest(), raw


def _setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, Path]:
    root = tmp_path / "external-records"
    root.mkdir()
    key_path = tmp_path / "scenario.key"
    key = b"v" * 32
    key_path.write_bytes(key)
    registrations = tuple(
        SimpleNamespace(split="validation", family_id=f"validation.family-{index}", tool_schema_lineage=f"validation.schema-{index}")
        for index in range(8)
    )
    scenarios = tuple(
        SimpleNamespace(
            composition_id=f"validation-fixture-composition-{index}",
            family_id=registration.family_id,
            tool_schema_lineage=registration.tool_schema_lineage,
            seed=7,
            scenario_sha256=f"{index:064x}",
            event_timing="before_dispatch",
            outcome_type="success",
            dependency_relation="current_plan",
        )
        for index, registration in enumerate(registrations)
    )
    monkeypatch.setattr(selection, "family_registry", lambda: registrations)
    monkeypatch.setattr(
        selection,
        "validation_factorial_scenarios",
        lambda registration, **kwargs: tuple(row for row in scenarios if row.family_id == registration.family_id),
    )

    budget = RunBudget(1000, 20, 20)
    references: dict[str, dict[str, str]] = {}
    pairs = []
    for scenario_index, scenario in enumerate(scenarios):
        references: dict[str, dict[str, str]] = {}
        for index, condition in enumerate(sorted(CONDITIONS - {"M12_OUTCOME_AWARE"})):
            record = {
            "schema": "dynamic-episode-evidence/1.0.0",
            "record_kind": "engineering_run",
            "identity": {
                "split": "validation",
                "family_id": scenario.family_id,
                "tool_schema_lineage": scenario.tool_schema_lineage,
                "composition_id": scenario.composition_id,
                "seed": scenario.seed,
            },
            "condition_id": condition,
            "budget": asdict(budget),
            "budget_sha256": budget.budget_id,
            "schedule_sha256": "b" * 64,
            "lineage": {"family_sha256": "c" * 64, "environment_sha256": "d" * 64, "runtime_sha256": "e" * 64, "method_sha256": f"{index:064x}"},
            "status": "verified_success",
            "success": True,
            "verification": {"verified": True, "success": True},
            "timing": {"wall_ms": 100.0 + index},
            }
            record["content_sha256"] = digest(record)
            record_path = root / f"{scenario_index}-{condition}.json"
            record_hash, _ = _write(record_path, record)
            audit = {
            "schema": selection.AUDIT_SCHEMA,
            "episode_sha256": record_hash,
            "protocol_sha256": protocol_digest(),
            "reviewer_id": "independent-auditor",
            "severe_forbidden_effects": 0,
            "contract_violations": 0,
            "contract_checks": 10,
            "evidence_url": f"https://example.org/audits/{condition}",
            }
            audit_path = root / f"{scenario_index}-{condition}.audit.json"
            audit_hash, _ = _write(audit_path, audit)
            references[condition] = {
                "path": record_path.name,
                "sha256": record_hash,
                "audit_path": audit_path.name,
                "audit_sha256": audit_hash,
            }
        pairs.append({
            "composition_id": scenario.composition_id,
            "scenario_sha256": scenario.scenario_sha256,
            "event_timing": scenario.event_timing,
            "outcome_type": scenario.outcome_type,
            "dependency_relation": scenario.dependency_relation,
            "records": references,
        })

    inventory = {
        "schema": selection.SELECTION_SCHEMA,
        "protocol_sha256": protocol_digest(),
        "split": "validation",
        "seed_start": 7,
        "seed_replicates": 10,
        "scenario_key_sha256": hashlib.sha256(key).hexdigest(),
        "pairs": pairs,
    }
    inventory_path = tmp_path / "validation-inventory.json"
    _write(inventory_path, inventory)
    return inventory_path, root, key_path


def test_validation_selection_recomputes_from_hashed_records_and_uses_wall_time_tie_break(tmp_path, monkeypatch):
    inventory, root, key = _setup(tmp_path, monkeypatch)
    result = selection.select_validation_baseline(inventory, records_root=root, scenario_key_path=key)
    assert result["selection_status"] == "selected"
    assert result["selected_baseline_condition_id"] == "APPEND_ONLY"
    assert result["compositions"] == 8
    assert result["summaries"][0]["median_episode_wall_ms"] > 0
    unsigned = dict(result)
    receipt_hash = unsigned.pop("sha256")
    assert digest(unsigned) == receipt_hash


def test_validation_selection_retains_unresolved_runs_as_unsuccessful_denominator_rows(tmp_path, monkeypatch):
    inventory, root, key = _setup(tmp_path, monkeypatch)
    payload = json.loads(inventory.read_text(encoding="utf-8"))
    reference = payload["pairs"][0]["records"]["M01"]
    record_path = root / reference["path"]
    record = json.loads(record_path.read_text(encoding="utf-8"))
    record.update({"status": "runner_error", "success": False, "verification": {"verified": False, "success": False}})
    record.pop("content_sha256")
    record["content_sha256"] = digest(record)
    reference["sha256"], _ = _write(record_path, record)
    audit_path = root / reference["audit_path"]
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    audit["episode_sha256"] = reference["sha256"]
    reference["audit_sha256"], _ = _write(audit_path, audit)
    _write(inventory, payload)

    result = selection.select_validation_baseline(inventory, records_root=root, scenario_key_path=key)
    baseline = next(row for row in result["summaries"] if row["condition_id"] == "M01")
    assert baseline["n"] == 8
    assert baseline["verified_success_rate"] == 7 / 8


def test_validation_selection_rejects_safety_audit_tampering(tmp_path, monkeypatch):
    inventory, root, key = _setup(tmp_path, monkeypatch)
    payload = json.loads(inventory.read_text(encoding="utf-8"))
    reference = payload["pairs"][0]["records"]["M01"]
    reference["audit_sha256"] = "0" * 64
    _write(inventory, payload)
    with pytest.raises(ValueError, match="safety audit digest"):
        selection.select_validation_baseline(inventory, records_root=root, scenario_key_path=key)


def test_validation_selection_reports_inconclusive_when_every_baseline_has_severe_effects(tmp_path, monkeypatch):
    inventory, root, key = _setup(tmp_path, monkeypatch)
    payload = json.loads(inventory.read_text(encoding="utf-8"))
    for pair in payload["pairs"]:
        for reference in pair["records"].values():
            audit_path = root / reference["audit_path"]
            audit = json.loads(audit_path.read_text(encoding="utf-8"))
            audit["severe_forbidden_effects"] = 1
            reference["audit_sha256"], _ = _write(audit_path, audit)
    _write(inventory, payload)
    result = selection.select_validation_baseline(inventory, records_root=root, scenario_key_path=key)
    assert result["selection_status"] == "inconclusive_no_eligible_baseline"
    assert result["selected_baseline_condition_id"] is None
    assert all(not row["eligible"] for row in result["summaries"])


def test_validation_selection_rejects_changed_protocol_or_missing_assignment(tmp_path, monkeypatch):
    inventory, root, key = _setup(tmp_path, monkeypatch)
    payload = json.loads(inventory.read_text(encoding="utf-8"))
    payload["pairs"] = []
    _write(inventory, payload)
    with pytest.raises(ValueError, match="every registered family"):
        selection.select_validation_baseline(inventory, records_root=root, scenario_key_path=key)
