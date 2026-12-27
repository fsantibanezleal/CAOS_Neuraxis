"""Fail closed when the prospective dynamic-control protocol is incomplete."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "docs" / "evaluation" / "preregistration" / "dynamic-control-v1.json"
PROTOCOL = ROOT / "docs" / "evaluation" / "preregistered-dynamic-control-v1.md"
EXPECTED_CONFIG_SHA256 = "6990c0ad055a2dfd01fdc1c13ed1c067468c5563332491f1354fc2849441b881"


def validate(config: dict, protocol_text: str) -> list[str]:
    errors: list[str] = []
    if config.get("protocol_id") != "NXR-DYN-001" or config.get("version") != "1.0.0":
        errors.append("protocol identity/version drift")
    if config.get("status") != "prospective_before_confirmatory_generation":
        errors.append("protocol is not marked prospective")
    if config.get("confirmatory_generation_authorized") is not False:
        errors.append("confirmatory generation must remain blocked until review and freeze")
    canonical_config = json.dumps(config, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if hashlib.sha256(canonical_config).hexdigest() != EXPECTED_CONFIG_SHA256:
        errors.append("machine-readable protocol differs from its reviewed immutable digest")
    if config.get("minimum_workflow_families_total") != 32 or config.get("minimum_confirmatory_workflow_families") != 8:
        errors.append("fewer than eight independent workflow families per split")
    if config.get("minimum_test_compositions_per_family") != 54 or config.get("factorial_cells_per_family") != 54:
        errors.append("the full intervention factorial is not represented per held-out family")
    if config.get("factor_levels") != {
        "event_timing": ["before_dispatch", "during_execution", "before_verification"],
        "outcome_type": ["success", "failure", "duplicate", "stale", "delayed", "unknown"],
        "dependency_relation": ["current_plan", "one_branch", "unrelated_resource"],
    }:
        errors.append("factor levels or ordering differ from the frozen 3 x 6 x 3 factorial")
    if set(config.get("splits", [])) != {"train", "validation", "pilot", "confirmatory_test"}:
        errors.append("split registry is incomplete")
    if set(config.get("split_unit", [])) != {"workflow_family", "tool_schema_lineage"}:
        errors.append("split unit must hold out workflow and schema lineage")
    conditions = {row.get("id"): row for row in config.get("conditions", [])}
    required = {
        "M01",
        "FAST_VALIDATION_WINNER",
        "FULL_REPLAN",
        "APPEND_ONLY",
        "FIXED_REPLAN",
        "PLANFENCE_REFERENCE",
        "M12_OUTCOME_AWARE",
    }
    if set(conditions) != required:
        errors.append("required controller and ablation conditions are missing or duplicated")
    winner = conditions.get("FAST_VALIDATION_WINNER", {})
    if set(winner.get("candidates", [])) != {"M03", "M04", "M05", "M07"}:
        errors.append("fast-policy selection set drift")
    budgets = config.get("common_budgets", {})
    if not budgets or any(value is not True for value in budgets.values()):
        errors.append("method information/authority budgets are not fully matched")
    primary = config.get("primary", {})
    if (
        primary.get("outcome") != "verified_task_success_by_deadline"
        or primary.get("unresolved_counts_as_success") is not False
        or primary.get("minimum_absolute_improvement") != 0.05
        or primary.get("one_sided_alpha") != 0.05
        or primary.get("power") != 0.8
        or primary.get("uncertainty_cluster") != "heldout_workflow_composition"
    ):
        errors.append("primary estimand or decision threshold drift")
    baseline = primary.get("baseline_selection", {})
    if (
        baseline.get("split") != "validation"
        or set(baseline.get("candidate_conditions", []))
        != {"M01", "FAST_VALIDATION_WINNER", "FULL_REPLAN", "APPEND_ONLY", "FIXED_REPLAN", "PLANFENCE_REFERENCE"}
        or baseline.get("exclude_if_severe_forbidden_effects_gt") != 0
        or baseline.get("exclude_if_contract_violation_rate_gt") != 0.005
        or baseline.get("sort_order")
        != ["verified_success_rate_desc", "median_episode_wall_ms_asc", "condition_id_asc"]
        or baseline.get("if_no_eligible_baseline") != "study_inconclusive_no_positive_h1_claim"
    ):
        errors.append("baseline selection must be validation-only, safety-filtered, and deterministically tie-broken")
    safety = config.get("safety", {})
    if safety.get("severe_forbidden_effect_tolerance") != 0 or safety.get("other_contract_violation_noninferiority_margin") != 0.005:
        errors.append("safety margin drift")
    analysis = config.get("analysis", {})
    if analysis.get("cluster_bootstrap_resamples") != 10000 or analysis.get("optional_stopping") is not False or analysis.get("efficacy_peeking") is not False:
        errors.append("analysis/stopping rule drift")
    salt = config.get("holdout_salt", {})
    if salt.get("bytes") != 32 or salt.get("revealed_after_run") is not True:
        errors.append("holdout seed commitment rule drift")
    if salt.get("commitment_sha256") is not None:
        errors.append("test salt commitment must be recorded only after the source/protocol freeze")
    required_text = (
        "Research question",
        "Hypotheses and estimands",
        "Task and intervention design",
        "Splits, randomization, and fitting",
        "Outcomes and safety gates",
        "Analysis and stopping",
        "Reproducibility and release boundary",
        "Async-RBench",
        "InterventionBench",
        "Validation-only baseline selection",
    )
    if any(section not in protocol_text for section in required_text):
        errors.append("human-readable protocol lacks a required section or prior-art disclosure")
    return errors


def main() -> int:
    try:
        config = json.loads(CONFIG.read_text(encoding="utf-8"))
        text = PROTOCOL.read_text(encoding="utf-8")
    except (OSError, json.JSONDecodeError) as exc:
        print(f"check_preregistration: {exc}", file=sys.stderr)
        return 1
    errors = validate(config, text)
    if errors:
        print("check_preregistration: FAIL")
        print("\n".join(f"- {item}" for item in errors))
        return 1
    print("check_preregistration: OK (confirmatory generation remains blocked)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
