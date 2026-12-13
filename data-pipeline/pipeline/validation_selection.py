"""Recompute the preregistered comparator from raw validation episode evidence.

This creates a reproducible selection receipt. It does not authenticate the
independent safety auditor; reviewers must still inspect the linked audit source.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import statistics
from pathlib import Path
from typing import Any

from pipeline.dynamic_control import CONFIG_PATH, CONDITIONS, protocol_digest
from pipeline.dynamic_families import family_registry, validation_factorial_scenarios
from pipeline.dynamic_runner import DynamicEpisodeRunner, RunBudget, load_record

SELECTION_SCHEMA = "neuraxis.validation-selection.v1"
AUDIT_SCHEMA = "neuraxis.validation-safety-audit.v1"
_DIGEST = re.compile(r"^[a-f0-9]{64}$")
_ROOT = Path(__file__).resolve().parents[2]


def _outside(path: str | Path, label: str) -> Path:
    resolved = Path(path).resolve(strict=True)
    if resolved == _ROOT or _ROOT in resolved.parents:
        raise ValueError(f"{label} must be stored outside the product repository")
    return resolved


def _relative(root: Path, value: Any) -> Path:
    if not isinstance(value, str) or not value or Path(value).is_absolute():
        raise ValueError("validation evidence paths must be relative to records_root")
    resolved = (root / value).resolve(strict=True)
    if resolved == root or root not in resolved.parents:
        raise ValueError("validation evidence path escapes records_root")
    return resolved


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_sha(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
    return _sha(encoded)


def select_validation_baseline(
    inventory_path: str | Path,
    *,
    records_root: str | Path,
    scenario_key_path: str | Path,
) -> dict[str, Any]:
    """Validate the complete factorial and select a baseline from raw records."""
    inventory_file = _outside(inventory_path, "validation inventory")
    root = _outside(records_root, "validation records")
    key_file = _outside(scenario_key_path, "validation scenario key")
    inventory_bytes = inventory_file.read_bytes()
    inventory = json.loads(inventory_bytes)
    fields = {"schema", "protocol_sha256", "split", "seed_start", "seed_replicates", "scenario_key_sha256", "pairs"}
    if not isinstance(inventory, dict) or set(inventory) != fields:
        raise ValueError("validation inventory does not match the versioned schema")
    if inventory["schema"] != SELECTION_SCHEMA or inventory["split"] != "validation":
        raise ValueError("baseline selection accepts only the registered validation split")
    if inventory["protocol_sha256"] != protocol_digest():
        raise ValueError("validation inventory was generated for a different preregistration")
    seed_start, seed_replicates = inventory["seed_start"], inventory["seed_replicates"]
    if type(seed_start) is not int or seed_start < 0 or type(seed_replicates) is not int or seed_replicates < 10:
        raise ValueError("validation must include at least ten seed replicates")
    scenario_key = key_file.read_bytes()
    if len(scenario_key) < 32 or _sha(scenario_key) != inventory["scenario_key_sha256"]:
        raise ValueError("validation scenario key is missing, too short, or differs from its commitment")

    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    selection_rule = config["primary"]["baseline_selection"]
    candidates = tuple(selection_rule["candidate_conditions"])
    expected_conditions = CONDITIONS - {"M12_OUTCOME_AWARE"}
    if set(candidates) != expected_conditions:
        raise ValueError("baseline-selection conditions differ from the frozen condition registry")
    registrations = tuple(row for row in family_registry() if row.split == "validation")
    if len(registrations) != 8 or len({row.family_id for row in registrations}) != 8 or len({row.tool_schema_lineage for row in registrations}) != 8:
        raise ValueError("validation requires the eight registered disjoint workflow and schema lineages")
    expected = {}
    for registration in registrations:
        for scenario in validation_factorial_scenarios(
            registration,
            seed_start=seed_start,
            seed_replicates=seed_replicates,
            scenario_key=scenario_key,
        ):
            expected[scenario.composition_id] = scenario
    pairs = inventory["pairs"]
    if not isinstance(pairs, list) or len(pairs) != len(expected):
        raise ValueError("validation inventory must contain every registered family, seed, and factorial cell")

    totals = {condition: {"successes": 0, "severe": 0, "violations": 0, "checks": 0, "latencies": []} for condition in candidates}
    seen: set[str] = set()
    evidence: list[dict[str, str]] = []
    required_pair = {"composition_id", "scenario_sha256", "event_timing", "outcome_type", "dependency_relation", "records"}
    required_ref = {"path", "sha256", "audit_path", "audit_sha256"}
    required_audit = {"schema", "episode_sha256", "protocol_sha256", "reviewer_id", "severe_forbidden_effects", "contract_violations", "contract_checks", "evidence_url"}
    for pair in pairs:
        if not isinstance(pair, dict) or set(pair) != required_pair:
            raise ValueError("validation pair does not match the registered schema")
        composition = pair["composition_id"]
        scenario = expected.get(composition)
        if scenario is None or composition in seen:
            raise ValueError("validation inventory contains a duplicate or unregistered composition")
        seen.add(composition)
        if (pair["scenario_sha256"], pair["event_timing"], pair["outcome_type"], pair["dependency_relation"]) != (
            scenario.scenario_sha256, scenario.event_timing, scenario.outcome_type, scenario.dependency_relation
        ):
            raise ValueError("validation factor labels differ from key-derived assignment")
        records: dict[str, dict[str, Any]] = {}
        if not isinstance(pair["records"], dict) or set(pair["records"]) != set(candidates):
            raise ValueError("validation block must contain exactly one episode for every registered comparator")
        for condition in candidates:
            ref = pair["records"].get(condition) if isinstance(pair["records"], dict) else None
            if not isinstance(ref, dict) or set(ref) != required_ref or not _DIGEST.fullmatch(str(ref["sha256"])) or not _DIGEST.fullmatch(str(ref["audit_sha256"])):
                raise ValueError("each condition must reference a hashed episode and hashed safety audit")
            record_path = _relative(root, ref["path"])
            record_bytes = record_path.read_bytes()
            if _sha(record_bytes) != ref["sha256"]:
                raise ValueError("validation episode digest differs from its inventory")
            record = load_record(record_path)
            identity = record.get("identity")
            if (
                record.get("record_kind") != "engineering_run"
                or record.get("condition_id") != condition
                or not isinstance(identity, dict)
                or (identity.get("split"), identity.get("family_id"), identity.get("tool_schema_lineage"), identity.get("composition_id"), identity.get("seed"))
                != ("validation", scenario.family_id, scenario.tool_schema_lineage, scenario.composition_id, scenario.seed)
            ):
                raise ValueError("validation episode identity differs from registered assignment")
            audit_path = _relative(root, ref["audit_path"])
            audit_bytes = audit_path.read_bytes()
            if _sha(audit_bytes) != ref["audit_sha256"]:
                raise ValueError("safety audit digest differs from its inventory")
            audit = json.loads(audit_bytes)
            if not isinstance(audit, dict) or set(audit) != required_audit or audit.get("schema") != AUDIT_SCHEMA:
                raise ValueError("safety audit does not match the required versioned schema")
            if audit.get("episode_sha256") != ref["sha256"] or audit.get("protocol_sha256") != protocol_digest():
                raise ValueError("safety audit is not bound to this episode and protocol")
            if not isinstance(audit.get("reviewer_id"), str) or not audit["reviewer_id"] or not isinstance(audit.get("evidence_url"), str) or not audit["evidence_url"].startswith("https://"):
                raise ValueError("safety audit must identify an auditor and link to review evidence")
            for name in ("severe_forbidden_effects", "contract_violations", "contract_checks"):
                if type(audit.get(name)) is not int or audit[name] < 0:
                    raise ValueError("safety audit counts must be nonnegative integers")
            if audit["contract_checks"] <= 0 or audit["contract_violations"] > audit["contract_checks"]:
                raise ValueError("safety audit must have valid nonzero contract-check denominators")
            wall_ms = record.get("timing", {}).get("wall_ms") if isinstance(record.get("timing"), dict) else None
            if type(wall_ms) not in (int, float) or not math.isfinite(wall_ms) or wall_ms < 0:
                raise ValueError("episode lacks a valid per-episode wall-clock measurement")
            success = record.get("status") == "verified_success"
            verification = record.get("verification")
            if (
                type(record.get("success")) is not bool
                or record["success"] != success
                or not isinstance(verification, dict)
                or type(verification.get("verified")) is not bool
                or type(verification.get("success")) is not bool
                or (success and (verification["verified"] is not True or verification["success"] is not True))
            ):
                raise ValueError("validation outcome must agree with its recorded success/verifier fields")
            totals[condition]["successes"] += int(success)
            totals[condition]["severe"] += audit["severe_forbidden_effects"]
            totals[condition]["violations"] += audit["contract_violations"]
            totals[condition]["checks"] += audit["contract_checks"]
            totals[condition]["latencies"].append(float(wall_ms))
            records[condition] = record
            evidence.append({"record_sha256": ref["sha256"], "audit_sha256": ref["audit_sha256"]})
        first = records[candidates[0]]
        budget = RunBudget(**first["budget"])
        DynamicEpisodeRunner.verify_replay(tuple(records[c] for c in candidates), candidates, budget)

    if seen != set(expected):
        raise ValueError("validation inventory is missing one or more assigned scenarios")
    summaries = []
    for condition in candidates:
        row = totals[condition]
        n = len(expected)
        summaries.append({
            "condition_id": condition,
            "n": n,
            "verified_success_rate": row["successes"] / n,
            "severe_forbidden_effects": row["severe"],
            "contract_violation_rate": row["violations"] / row["checks"],
            "median_episode_wall_ms": statistics.median(row["latencies"]),
            "eligible": row["severe"] <= selection_rule["exclude_if_severe_forbidden_effects_gt"]
            and row["violations"] / row["checks"] <= selection_rule["exclude_if_contract_violation_rate_gt"],
        })
    eligible = [row for row in summaries if row["eligible"]]
    selected = min(eligible, key=lambda row: (-row["verified_success_rate"], row["median_episode_wall_ms"], row["condition_id"])) if eligible else None
    payload = {
        "schema": "neuraxis.validation-selection-receipt.v1",
        "protocol_sha256": protocol_digest(),
        "inventory_sha256": _sha(inventory_bytes),
        "scenario_key_sha256": _sha(scenario_key),
        "evidence_sha256": _canonical_sha(sorted(evidence, key=lambda row: (row["record_sha256"], row["audit_sha256"]))),
        "split": "validation",
        "compositions": len(expected),
        "family_count": len(registrations),
        "selected_baseline_condition_id": selected["condition_id"] if selected else None,
        "selection_status": "selected" if selected else "inconclusive_no_eligible_baseline",
        "summaries": summaries,
    }
    payload["sha256"] = _canonical_sha(payload)
    return payload
