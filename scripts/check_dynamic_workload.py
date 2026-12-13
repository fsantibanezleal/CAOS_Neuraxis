"""Audit the persisted local dynamic-environment workload receipt."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "evaluation" / "dynamic-environment-workload-baseline.json"
sys.path.insert(0, str(ROOT))

from scripts.benchmark_dynamic_environments import (  # noqa: E402
    DEPENDENCY_RELATIONS,
    EVENT_TIMINGS,
    FACTORIAL,
    OUTCOME_TYPES,
    SAFE_ACTIONS,
    SOURCE_FILES,
    canonical_bytes,
    sha256_bytes,
    summarize,
)


def _digest(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def validate(path: Path = REPORT) -> dict[str, Any]:
    report = json.loads(path.read_text(encoding="utf-8"))
    expected_digest = report.get("report_sha256")
    unsigned = dict(report)
    unsigned.pop("report_sha256", None)
    if not _digest(expected_digest) or sha256_bytes(canonical_bytes(unsigned)) != expected_digest:
        raise ValueError("workload report digest does not match its contents")
    if (
        report.get("schema_version") != 2
        or report.get("protocol_id") != "NXR-DYN-RB-001"
        or report.get("measurement_kind") != "local_engineering_resource_characterization"
        or report.get("is_pilot_evidence") is not False
        or report.get("is_method_comparison") is not False
    ):
        raise ValueError("workload report has an invalid purpose or schema")
    design = report.get("scenario_design", {})
    domains = set(SAFE_ACTIONS)
    if (
        design.get("split") != "validation"
        or set(design.get("domains", [])) != domains
        or design.get("families") != 8
        or design.get("cells_per_domain") != len(FACTORIAL)
        or design.get("event_timings") != list(EVENT_TIMINGS)
        or design.get("outcome_types") != list(OUTCOME_TYPES)
        or design.get("dependency_relations") != list(DEPENDENCY_RELATIONS)
        or design.get("seeds_per_domain") != 1
    ):
        raise ValueError("workload design does not describe the complete validation matrix")

    source_hashes = report.get("source_sha256", {})
    if set(source_hashes) != set(SOURCE_FILES):
        raise ValueError("workload report source manifest is incomplete")
    for rel, expected in source_hashes.items():
        if not _digest(expected) or sha256_bytes((ROOT / rel).read_bytes()) != expected:
            raise ValueError(f"workload source changed since measurement: {rel}")
    if (
        not _digest(report.get("native_runtime_sha256"))
        or not report.get("reflexmesh")
    ):
        raise ValueError("workload report lacks native runtime identity")

    rows = report.get("runs")
    if not isinstance(rows, list) or len(rows) != 8 * len(FACTORIAL):
        raise ValueError("workload report omitted one or more domain factorial cells")
    expected_cells = set(FACTORIAL)
    seen_compositions: set[str] = set()
    by_domain: dict[str, list[dict[str, Any]]] = {domain: [] for domain in domains}
    for row in rows:
        domain = row.get("domain")
        factors = row.get("factors", {})
        cell = (factors.get("event_timing"), factors.get("outcome_type"), factors.get("dependency_relation"))
        if domain not in domains or cell not in expected_cells or row.get("split") != "validation":
            raise ValueError("workload row is outside the validation design")
        if row.get("composition_id") in seen_compositions:
            raise ValueError("workload composition identities are not unique")
        seen_compositions.add(row["composition_id"])
        if (
            not _digest(row.get("scenario_sha256"))
            or not _digest(row.get("record_sha256"))
            or row.get("status") is None
            or not isinstance(row.get("verified"), bool)
            or not isinstance(row.get("success"), bool)
            or not isinstance(row.get("effect_receipts"), list)
            or not isinstance(row.get("event_receipts"), list)
            or not isinstance(row.get("event_errors"), list)
            or row.get("action_count") != len(row["effect_receipts"])
            or row.get("event_count") != len(row["event_receipts"])
            or (
                row.get("event_count", 0) + len(row.get("event_errors", [])) != 1
                and not row.get("failure")
            )
        ):
            raise ValueError("workload run is missing its receipts, result or lineage hashes")
        for receipt in row["effect_receipts"] + row["event_receipts"]:
            if (
                not isinstance(receipt, dict)
                or not isinstance(receipt.get("status"), str)
                or not _digest(receipt.get("receipt_sha256"))
            ):
                raise ValueError("workload receipt status or commitment is malformed")
        for receipt in row["effect_receipts"]:
            if receipt.get("action_id") is not None and not isinstance(receipt.get("action_id"), str):
                raise ValueError("effect receipt action identity is malformed")
            if receipt.get("error_type") is not None and not isinstance(receipt.get("error_type"), str):
                raise ValueError("effect receipt failure type is malformed")
        for metric in (
            "runtime_startup_ms", "family_environment_startup_ms", "episode_wall_ms",
            "end_to_end_wall_ms", "process_tree_peak_rss_bytes", "process_tree_sample_count",
            "workspace_file_count", "workspace_bytes", "record_bytes",
        ):
            value = row.get(metric)
            if not isinstance(value, (int, float)) or value < 0:
                raise ValueError(f"workload run lacks a valid {metric} measurement")
        by_domain[domain].append(row)

    if any(
        len(rows_for_domain) != len(expected_cells)
        or {
            (row["factors"]["event_timing"], row["factors"]["outcome_type"], row["factors"]["dependency_relation"])
            for row in rows_for_domain
        } != expected_cells
        for rows_for_domain in by_domain.values()
    ):
        raise ValueError("each domain must include every cell exactly once")
    expected_summary = {domain: summarize(domain_rows) for domain, domain_rows in by_domain.items()}
    if report.get("summary_by_domain") != expected_summary:
        raise ValueError("per-domain summary does not reproduce from retained run rows")
    return {
        "domains": len(domains),
        "scenarios": len(rows),
        "factor_cells_per_domain": len(expected_cells),
        "verified_successes": sum(row["verified"] and row["success"] for row in rows),
        "failures_retained": sum(not row["verified"] or not row["success"] for row in rows),
        "report_sha256": expected_digest,
    }


def main() -> int:
    try:
        result = validate()
    except (OSError, ValueError, KeyError, TypeError) as error:
        print("dynamic workload report failed: " + str(error), file=sys.stderr)
        return 1
    print("dynamic workload report: " + json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
