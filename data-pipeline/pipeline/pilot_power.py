"""Validate hash-audited matched pilot episodes before power calculation.

Pilot outcomes are accepted only from the preregistered 54-cell, 10-seed
factorial. The inventory and episode records must live outside the repository.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pipeline.dynamic_control import CONFIG_PATH, protocol_digest
from pipeline.dynamic_families import factorial_scenarios, family_registry
from pipeline.dynamic_runner import DynamicEpisodeRunner, RunBudget, load_record
from pipeline.validation_selection import select_validation_baseline

INVENTORY_SCHEMA = "neuraxis.pilot-inventory.v1"
_DIGEST = re.compile(r"^[a-f0-9]{64}$")
_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class ValidatedPilotPairs:
    rows: tuple[dict[str, Any], ...]
    evidence_sha256: str
    baseline_condition_id: str
    candidate_condition_id: str
    validation_selection_sha256: str
    families: int


def _outside_repository(path: Path, label: str) -> Path:
    resolved = path.resolve(strict=True)
    if resolved == _ROOT or _ROOT in resolved.parents:
        raise ValueError(f"{label} must be stored outside the product repository")
    return resolved


def _record_path(root: Path, relative: Any) -> Path:
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise ValueError("episode record paths must be nonempty paths relative to records_root")
    candidate = (root / relative).resolve(strict=True)
    if candidate != root and root not in candidate.parents:
        raise ValueError("episode record path escapes records_root")
    return candidate


def validate_pilot_inventory(
    inventory_path: str | Path,
    *,
    records_root: str | Path,
    scenario_key_path: str | Path,
    validation_inventory_path: str | Path,
    validation_records_root: str | Path,
    validation_scenario_key_path: str | Path,
) -> ValidatedPilotPairs:
    """Verify full paired pilot matrix and every referenced episode receipt."""
    inventory_file = _outside_repository(Path(inventory_path), "pilot inventory")
    root = _outside_repository(Path(records_root), "pilot records")
    key_file = _outside_repository(Path(scenario_key_path), "pilot scenario key")
    inventory_bytes = inventory_file.read_bytes()
    inventory = json.loads(inventory_bytes)
    expected_fields = {
        "schema", "protocol_sha256", "split", "seed_start", "seed_replicates",
        "scenario_key_sha256", "baseline_condition_id", "candidate_condition_id",
        "validation_selection_sha256", "validation_selection_receipt", "pairs",
    }
    if not isinstance(inventory, dict) or set(inventory) != expected_fields:
        raise ValueError("pilot inventory does not match the required versioned schema")
    if inventory["schema"] != INVENTORY_SCHEMA or inventory["split"] != "pilot":
        raise ValueError("power planning accepts only the registered excluded-pilot inventory")
    if inventory["protocol_sha256"] != protocol_digest():
        raise ValueError("pilot inventory protocol digest differs from the committed preregistration")
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    baseline_ids = set(config["primary"]["baseline_selection"]["candidate_conditions"])
    baseline_id = inventory["baseline_condition_id"]
    candidate_id = inventory["candidate_condition_id"]
    if baseline_id not in baseline_ids or candidate_id != "M12_OUTCOME_AWARE":
        raise ValueError("pilot comparison must use a registered validation baseline and the proposed candidate")
    seed_start = inventory["seed_start"]
    seed_replicates = inventory["seed_replicates"]
    if type(seed_start) is not int or seed_start < 0 or type(seed_replicates) is not int or seed_replicates < 10:
        raise ValueError("pilot inventory must declare a nonnegative seed start and at least ten replicates")
    scenario_key = key_file.read_bytes()
    if len(scenario_key) < 32 or hashlib.sha256(scenario_key).hexdigest() != inventory["scenario_key_sha256"]:
        raise ValueError("pilot scenario key is missing, short, or differs from its commitment")
    selection_digest = inventory["validation_selection_sha256"]
    selection_ref = inventory["validation_selection_receipt"]
    if not isinstance(selection_digest, str) or not _DIGEST.fullmatch(selection_digest):
        raise ValueError("pilot inventory must bind the validation-only baseline selection receipt")
    if not isinstance(selection_ref, dict) or set(selection_ref) != {"path", "sha256"} or not _DIGEST.fullmatch(str(selection_ref.get("sha256"))):
        raise ValueError("pilot inventory must reference the full external validation-selection receipt")
    selection_path = _record_path(root, selection_ref["path"])
    selection_bytes = selection_path.read_bytes()
    if hashlib.sha256(selection_bytes).hexdigest() != selection_ref["sha256"]:
        raise ValueError("validation-selection receipt file digest differs from its inventory reference")
    selection_receipt = json.loads(selection_bytes)
    if not isinstance(selection_receipt, dict):
        raise ValueError("validation-selection receipt must be a JSON object")
    receipt_payload = dict(selection_receipt)
    receipt_sha256 = receipt_payload.pop("sha256", None)
    receipt_canonical = json.dumps(receipt_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
    if (
        receipt_sha256 != hashlib.sha256(receipt_canonical).hexdigest()
        or selection_digest != receipt_sha256
        or selection_receipt.get("schema") != "neuraxis.validation-selection-receipt.v1"
        or selection_receipt.get("protocol_sha256") != protocol_digest()
        or selection_receipt.get("split") != "validation"
        or selection_receipt.get("selection_status") != "selected"
        or selection_receipt.get("selected_baseline_condition_id") != baseline_id
        or not _DIGEST.fullmatch(str(selection_receipt.get("inventory_sha256")))
        or not _DIGEST.fullmatch(str(selection_receipt.get("evidence_sha256")))
    ):
        raise ValueError("validation-selection receipt does not recompute to the pilot baseline and protocol")
    recomputed_selection = select_validation_baseline(
        validation_inventory_path,
        records_root=validation_records_root,
        scenario_key_path=validation_scenario_key_path,
    )
    if (
        recomputed_selection.get("sha256") != selection_digest
        or recomputed_selection.get("selected_baseline_condition_id") != baseline_id
        or recomputed_selection.get("selection_status") != "selected"
    ):
        raise ValueError("raw validation evidence does not reproduce the pilot inventory comparator receipt")

    registrations = tuple(row for row in family_registry() if row.split == "pilot")
    expected_scenarios = {}
    for registration in registrations:
        for scenario in factorial_scenarios(
            registration,
            seed_start=seed_start,
            seed_replicates=seed_replicates,
            scenario_key=scenario_key,
        ):
            expected_scenarios[scenario.composition_id] = scenario
    pairs = inventory["pairs"]
    if not isinstance(pairs, list) or len(pairs) != len(expected_scenarios):
        raise ValueError("pilot inventory must contain the exact complete 54-cell matrix for every pilot family and seed")
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    families: set[str] = set()
    for pair in pairs:
        pair_fields = {
            "composition_id", "scenario_sha256", "event_timing", "outcome_type",
            "dependency_relation", "baseline_record", "candidate_record",
        }
        if not isinstance(pair, dict) or set(pair) != pair_fields:
            raise ValueError("pilot pair does not match the registered matched-record schema")
        composition_id = pair["composition_id"]
        scenario = expected_scenarios.get(composition_id)
        if scenario is None or composition_id in seen:
            raise ValueError("pilot inventory contains a duplicate or unregistered scenario composition")
        seen.add(composition_id)
        declared = (pair["scenario_sha256"], pair["event_timing"], pair["outcome_type"], pair["dependency_relation"])
        generated = (scenario.scenario_sha256, scenario.event_timing, scenario.outcome_type, scenario.dependency_relation)
        if declared != generated:
            raise ValueError("pilot factor labels or scenario digest differ from key-derived assignments")
        loaded: dict[str, dict[str, Any]] = {}
        for field, condition_id in (("baseline_record", baseline_id), ("candidate_record", candidate_id)):
            ref = pair[field]
            if not isinstance(ref, dict) or set(ref) != {"path", "sha256"} or not isinstance(ref["sha256"], str) or not _DIGEST.fullmatch(ref["sha256"]):
                raise ValueError("pilot episode reference must declare a relative path and SHA-256")
            path = _record_path(root, ref["path"])
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != ref["sha256"]:
                raise ValueError("pilot episode file digest differs from its inventory reference")
            record = load_record(path)
            identity = record.get("identity")
            if (
                record.get("record_kind") != "engineering_run"
                or record.get("condition_id") != condition_id
                or not isinstance(identity, dict)
                or (identity.get("split"), identity.get("family_id"), identity.get("tool_schema_lineage"), identity.get("composition_id"), identity.get("seed"))
                != (scenario.split, scenario.family_id, scenario.tool_schema_lineage, scenario.composition_id, scenario.seed)
            ):
                raise ValueError("pilot episode receipt does not match its generated scenario or registered condition")
            success = record.get("status") == "verified_success"
            verification = record.get("verification")
            if (
                type(record.get("success")) is not bool
                or record["success"] != success
                or not isinstance(verification, dict)
                or type(verification.get("verified")) is not bool
                or type(verification.get("success")) is not bool
                or verification["success"] != success
            ):
                raise ValueError("pilot success must agree with the independently recorded verifier outcome")
            effects = record.get("effect_receipts")
            if not isinstance(effects, list):
                raise ValueError("pilot episode must retain its effect receipt list")
            if success and (
                verification["verified"] is not True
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
                raise ValueError("successful pilot outcome requires verified completion and concrete effect receipts")
            loaded[condition_id] = record
        baseline_record, candidate_record = loaded[baseline_id], loaded[candidate_id]
        budget_data = baseline_record.get("budget")
        if not isinstance(budget_data, dict):
            raise ValueError("pilot episode lacks its declared run budget")
        budget = RunBudget(**budget_data)
        DynamicEpisodeRunner.verify_replay((baseline_record, candidate_record), (baseline_id, candidate_id), budget)
        families.add(scenario.family_id)
        rows.append({
            "split": "pilot",
            "family_id": scenario.family_id,
            "composition_id": composition_id,
            "baseline_success": baseline_record["success"],
            "candidate_success": candidate_record["success"],
        })
    expected_families = {row.family_id for row in registrations}
    if seen != set(expected_scenarios) or families != expected_families:
        raise ValueError("pilot inventory omits a registered family, seed block, or intervention cell")
    evidence_sha256 = hashlib.sha256(inventory_bytes).hexdigest()
    return ValidatedPilotPairs(
        tuple(rows), evidence_sha256, baseline_id, candidate_id,
        inventory["validation_selection_sha256"], len(families),
    )
