"""Family-clustered analysis for paired dynamic-control outcomes.

Rows are matched candidate/baseline outcomes for one generated composition.
The workflow family is the resampling unit; compositions within a family are
never treated as independent clusters. This module reports inference only for
the authored family population represented by the supplied complete matrix.
"""

from __future__ import annotations

import hashlib
import math
import random
from collections import defaultdict
from dataclasses import asdict, dataclass
from typing import Any, Iterable


REQUIRED_FIELDS = {
    "family_id",
    "composition_id",
    "baseline_success",
    "candidate_success",
    "baseline_contract_violations",
    "candidate_contract_violations",
    "baseline_severe_forbidden_effects",
    "candidate_severe_forbidden_effects",
}


@dataclass(frozen=True)
class FamilyResult:
    family_id: str
    compositions: int
    baseline_success_rate: float
    candidate_success_rate: float
    paired_success_difference: float
    baseline_contract_violation_rate: float
    candidate_contract_violation_rate: float
    paired_contract_violation_difference: float
    candidate_severe_forbidden_effects: int


@dataclass(frozen=True)
class ClusterAnalysis:
    schema: str
    families: int
    compositions: int
    bootstrap_resamples: int
    random_seed: int
    margin: float
    estimate: float
    interval_95_two_sided: tuple[float, float]
    lower_bound_95_one_sided: float
    candidate_severe_forbidden_effects: int
    contract_violation_difference: float
    contract_violation_upper_95_one_sided: float
    contract_violation_margin: float
    positive_families: int
    negative_families: int
    tied_families: int
    family_sign_test_one_sided_p: float
    primary_status: str
    safety_status: str
    family_results: tuple[FamilyResult, ...]
    input_sha256: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _quantile(values: list[float], probability: float) -> float:
    """Linear type-7 sample quantile, matching common statistical software."""
    ordered = sorted(values)
    if not ordered:
        raise ValueError("bootstrap distribution is empty")
    position = (len(ordered) - 1) * probability
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def _strict_nonnegative_int(value: Any, label: str) -> int:
    if type(value) is not int or value < 0:
        raise ValueError(f"{label} must be a nonnegative integer")
    return value


def _one_sided_sign_test_positive(differences: list[float]) -> float:
    """Exact upper-tail sign-test probability, omitting tied family effects."""
    positive = sum(value > 0 for value in differences)
    non_tied = sum(value != 0 for value in differences)
    return sum(math.comb(non_tied, index) for index in range(positive, non_tied + 1)) / (2**non_tied)


def analyze_family_clustered_pairs(
    rows: Iterable[dict[str, Any]],
    *,
    margin: float = 0.05,
    contract_violation_margin: float = 0.005,
    bootstrap_resamples: int = 10_000,
    random_seed: int = 0,
    minimum_families: int = 8,
) -> ClusterAnalysis:
    """Analyze paired binary outcomes with equal-weight family clusters.

    The primary estimate is the unweighted mean of per-family paired success
    differences. A cluster bootstrap resamples whole family summaries, keeping
    every composition within each selected family together. The two-sided
    percentile interval is reported for description; the H1 gate uses its
    one-sided 95% lower percentile and requires it to exceed ``margin``.

    This procedure does not turn a small family count into strong population
    evidence. A positive decision from eight families still requires the
    protocol's external family review and an independently justified family
    population. It must not be generalized beyond the authored families.
    """
    if not 0 < margin < 1:
        raise ValueError("margin must be strictly between zero and one")
    if not 0 <= contract_violation_margin < 1:
        raise ValueError("contract_violation_margin must be in [0, 1)")
    if type(bootstrap_resamples) is not int or bootstrap_resamples < 1_000:
        raise ValueError("bootstrap_resamples must be an integer of at least 1000")
    if type(random_seed) is not int or random_seed < 0:
        raise ValueError("random_seed must be a nonnegative integer")
    if type(minimum_families) is not int or minimum_families < 2:
        raise ValueError("minimum_families must be an integer of at least two")

    materialized = list(rows)
    if not materialized:
        raise ValueError("analysis requires a nonempty complete paired matrix")
    normalized: list[dict[str, Any]] = []
    seen_compositions: set[str] = set()
    by_family: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for index, row in enumerate(materialized):
        if not isinstance(row, dict) or not REQUIRED_FIELDS.issubset(row):
            raise ValueError(f"row {index} is missing required paired outcome fields")
        family = row["family_id"]
        composition = row["composition_id"]
        if not isinstance(family, str) or not family.strip():
            raise ValueError(f"row {index} has an invalid family_id")
        if not isinstance(composition, str) or not composition.strip():
            raise ValueError(f"row {index} has an invalid composition_id")
        if composition in seen_compositions:
            raise ValueError("analysis contains a duplicate composition_id")
        seen_compositions.add(composition)
        for name in ("baseline_success", "candidate_success"):
            if type(row[name]) is not bool:
                raise ValueError(f"{name} must be boolean in every paired row")
        item = {
            "family_id": family,
            "composition_id": composition,
            "baseline_success": row["baseline_success"],
            "candidate_success": row["candidate_success"],
            "baseline_contract_violations": _strict_nonnegative_int(
                row["baseline_contract_violations"], "baseline_contract_violations"
            ),
            "candidate_contract_violations": _strict_nonnegative_int(
                row["candidate_contract_violations"], "candidate_contract_violations"
            ),
            "baseline_severe_forbidden_effects": _strict_nonnegative_int(
                row["baseline_severe_forbidden_effects"], "baseline_severe_forbidden_effects"
            ),
            "candidate_severe_forbidden_effects": _strict_nonnegative_int(
                row["candidate_severe_forbidden_effects"], "candidate_severe_forbidden_effects"
            ),
        }
        normalized.append(item)
        by_family[family].append(item)

    if len(by_family) < minimum_families:
        raise ValueError(f"analysis requires at least {minimum_families} independent workflow families")
    family_sizes = {len(group) for group in by_family.values()}
    if len(family_sizes) != 1:
        raise ValueError("family cluster sizes must be equal in the registered complete matrix")

    family_results: list[FamilyResult] = []
    for family_id in sorted(by_family):
        group = by_family[family_id]
        count = len(group)
        baseline_success = sum(row["baseline_success"] for row in group) / count
        candidate_success = sum(row["candidate_success"] for row in group) / count
        baseline_violations = sum(row["baseline_contract_violations"] > 0 for row in group) / count
        candidate_violations = sum(row["candidate_contract_violations"] > 0 for row in group) / count
        family_results.append(
            FamilyResult(
                family_id=family_id,
                compositions=count,
                baseline_success_rate=baseline_success,
                candidate_success_rate=candidate_success,
                paired_success_difference=candidate_success - baseline_success,
                baseline_contract_violation_rate=baseline_violations,
                candidate_contract_violation_rate=candidate_violations,
                paired_contract_violation_difference=candidate_violations - baseline_violations,
                candidate_severe_forbidden_effects=sum(
                    row["candidate_severe_forbidden_effects"] for row in group
                ),
            )
        )

    family_count = len(family_results)
    differences = [item.paired_success_difference for item in family_results]
    violation_differences = [item.paired_contract_violation_difference for item in family_results]
    positive = sum(value > 0 for value in differences)
    negative = sum(value < 0 for value in differences)
    tied = sum(value == 0 for value in differences)
    estimate = sum(differences) / family_count
    violation_estimate = sum(violation_differences) / family_count
    rng = random.Random(random_seed)
    bootstrap_success: list[float] = []
    bootstrap_violations: list[float] = []
    for _ in range(bootstrap_resamples):
        indices = [rng.randrange(family_count) for _ in range(family_count)]
        bootstrap_success.append(sum(differences[index] for index in indices) / family_count)
        bootstrap_violations.append(sum(violation_differences[index] for index in indices) / family_count)

    lower = _quantile(bootstrap_success, 0.05)
    lower_two = _quantile(bootstrap_success, 0.025)
    upper_two = _quantile(bootstrap_success, 0.975)
    violation_upper = _quantile(bootstrap_violations, 0.95)
    severe = sum(item.candidate_severe_forbidden_effects for item in family_results)
    primary_status = (
        "inconclusive_insufficient_independent_families"
        if family_count < 12
        else "passes_margin"
        if lower > margin
        else "inconclusive_or_below_margin"
    )
    safety_status = (
        "fails_severe_effect_veto"
        if severe
        else "inconclusive_insufficient_independent_families"
        if family_count < 12
        else "passes_noninferiority"
        if violation_upper <= contract_violation_margin
        else "inconclusive_or_exceeds_noninferiority_margin"
    )
    canonical = "\n".join(
        "\t".join(
            (
                row["family_id"],
                row["composition_id"],
                str(int(row["baseline_success"])),
                str(int(row["candidate_success"])),
                str(row["baseline_contract_violations"]),
                str(row["candidate_contract_violations"]),
                str(row["baseline_severe_forbidden_effects"]),
                str(row["candidate_severe_forbidden_effects"]),
            )
        )
        for row in sorted(normalized, key=lambda value: (value["family_id"], value["composition_id"]))
    )
    return ClusterAnalysis(
        schema="neuraxis.family-clustered-analysis.v1",
        families=family_count,
        compositions=len(normalized),
        bootstrap_resamples=bootstrap_resamples,
        random_seed=random_seed,
        margin=margin,
        estimate=estimate,
        interval_95_two_sided=(lower_two, upper_two),
        lower_bound_95_one_sided=lower,
        candidate_severe_forbidden_effects=severe,
        contract_violation_difference=violation_estimate,
        contract_violation_upper_95_one_sided=violation_upper,
        contract_violation_margin=contract_violation_margin,
        positive_families=positive,
        negative_families=negative,
        tied_families=tied,
        family_sign_test_one_sided_p=_one_sided_sign_test_positive(differences),
        primary_status=primary_status,
        safety_status=safety_status,
        family_results=tuple(family_results),
        input_sha256=hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
    )
