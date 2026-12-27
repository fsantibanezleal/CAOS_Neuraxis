from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline.cluster_analysis import analyze_family_clustered_pairs  # noqa: E402


def _rows(*, families: int = 12, candidate_successes: int = 4, severe: int = 0, candidate_violation: int = 0):
    rows = []
    for family_index in range(families):
        for cell in range(4):
            rows.append(
                {
                    "family_id": f"family-{family_index:02d}",
                    "composition_id": f"family-{family_index:02d}-cell-{cell}",
                    "baseline_success": cell < 3,
                    "candidate_success": cell < candidate_successes,
                    "baseline_contract_violations": 0,
                    "candidate_contract_violations": int(cell == 0 and candidate_violation > 0),
                    "baseline_severe_forbidden_effects": 0,
                    "candidate_severe_forbidden_effects": int(cell == 0 and severe > 0),
                }
            )
    return rows


def test_cluster_analysis_is_deterministic_and_equal_weights_families():
    rows = _rows(families=12)
    first = analyze_family_clustered_pairs(rows, random_seed=71)
    second = analyze_family_clustered_pairs(rows, random_seed=71)
    assert first == second
    assert first.estimate == pytest.approx(0.25)
    assert first.families == 12
    assert first.compositions == 48
    assert first.primary_status == "passes_margin"
    assert first.positive_families == 12
    assert first.family_sign_test_one_sided_p == pytest.approx(1 / 4096)


def test_eight_families_do_not_support_confirmatory_cluster_claim():
    result = analyze_family_clustered_pairs(_rows(families=8))
    assert result.estimate == pytest.approx(0.25)
    assert result.primary_status == "inconclusive_insufficient_independent_families"
    assert result.safety_status == "inconclusive_insufficient_independent_families"


def test_candidate_severe_effect_vetoes_positive_primary_result():
    result = analyze_family_clustered_pairs(_rows(severe=1))
    assert result.primary_status == "passes_margin"
    assert result.safety_status == "fails_severe_effect_veto"


def test_contract_violation_gate_uses_family_cluster_upper_bound():
    result = analyze_family_clustered_pairs(_rows(candidate_violation=1))
    assert result.contract_violation_difference > 0
    assert result.contract_violation_upper_95_one_sided > result.contract_violation_margin
    assert result.safety_status == "inconclusive_or_exceeds_noninferiority_margin"


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda rows: rows.append(rows[0]), "duplicate composition_id"),
        (lambda rows: rows[0].pop("candidate_success"), "missing required"),
        (lambda rows: rows[0].update(candidate_success=1), "must be boolean"),
        (lambda rows: rows[0].update(candidate_contract_violations=-1), "nonnegative integer"),
    ],
)
def test_cluster_analysis_rejects_corrupt_or_incomplete_pairs(mutate, message):
    rows = _rows()
    mutate(rows)
    with pytest.raises(ValueError, match=message):
        analyze_family_clustered_pairs(rows)


def test_cluster_analysis_rejects_unequal_family_cluster_sizes():
    rows = _rows()
    rows.pop()
    with pytest.raises(ValueError, match="cluster sizes must be equal"):
        analyze_family_clustered_pairs(rows)
