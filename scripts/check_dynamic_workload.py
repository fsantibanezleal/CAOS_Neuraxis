"""Audit the persisted local dynamic-environment workload receipt."""

from __future__ import annotations

import json
import re
import sys
import argparse
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "evaluation" / "dynamic-environment-workload-baseline.json"
SUMMARY = ROOT / "docs" / "evaluation" / "dynamic-environment-workload-baseline.md"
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


def _load_and_validate_report(path: Path = REPORT) -> dict[str, Any]:
    report = json.loads(path.read_text(encoding="utf-8"))
    expected_digest = report.get("report_sha256")
    unsigned = dict(report)
    unsigned.pop("report_sha256", None)
    if not _digest(expected_digest) or sha256_bytes(canonical_bytes(unsigned)) != expected_digest:
        raise ValueError("workload report digest does not match its contents")
    if (
        report.get("schema_version") != 1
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


def render_summary(report: dict[str, Any]) -> str:
    def number(value: Any, digits: int = 2) -> str:
        return f"{float(value):.{digits}f}"

    rows = [
        "# Dynamic-family workload baseline",
        "",
        "## Scope and evidence boundary",
        "",
        "This is a local engineering characterization of the registered validation environments. It exercises a deterministic scripted workload through the native Reflexmesh Runtime; it is not pilot evidence, a method comparison, a learned-policy result, or a production-capacity estimate.",
        "",
        f"- Protocol: `{report['protocol_id']}`; report SHA-256: `{report['report_sha256']}`.",
        f"- Source revision: `{report['git_revision']}`; Reflexmesh `{report['reflexmesh']}`.",
        f"- Machine: {report['platform']}; {report['processor']}; {report['logical_cpus']} logical CPUs; Python {report['python']}.",
        f"- Design: {report['scenario_design']['families']} validation domains × {report['scenario_design']['cells_per_domain']} factor cells = {len(report['runs'])} scenarios, one seed per domain.",
        "- All task failures, broker failures, event errors, and unknown effect outcomes remain in the denominator.",
        "",
        "## Domain measurements",
        "",
        "| Domain | Verified success / 54 | Non-success | Episode p50 / p95 (ms) | Environment startup p50 (ms) | Process-tree RSS p50 (MiB) | Workspace files p50 | Workspace bytes p50 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for domain, summary in sorted(report["summary_by_domain"].items()):
        episode = summary["episode_wall_ms"]
        rss_mib = summary["sampled_process_tree_peak_rss_bytes"]["p50"] / (1024 * 1024)
        rows.append(
            f"| `{domain}` | {summary['verified_successes']} | {summary['scenario_count'] - summary['verified_successes']} | "
            f"{number(episode['p50'])} / {number(episode['p95'])} | {number(summary['environment_startup_ms']['p50'])} | "
            f"{number(rss_mib)} | {number(summary['workspace_file_count']['p50'])} | {number(summary['workspace_bytes']['p50'], 0)} |"
        )
    failure_counts: Counter[str] = Counter()
    effect_errors: Counter[str] = Counter()
    for summary in report["summary_by_domain"].values():
        failure_counts.update(summary["failures_by_phase_and_type"])
        effect_errors.update(summary["effect_errors_by_action_and_type"])
    rows.extend(["", "## Retained failure inventory", ""])
    if failure_counts:
        rows.extend(["| Failure class | Count |", "| --- | ---: |"])
        rows.extend(f"| `{name}` | {count} |" for name, count in sorted(failure_counts.items()))
    else:
        rows.append("No execution or verification failures were recorded.")
    if effect_errors:
        rows.extend(["", "Effect exception classes are redacted to action and type:", "", "| Action and exception | Count |", "| --- | ---: |"])
        rows.extend(f"| `{name}` | {count} |" for name, count in sorted(effect_errors.items()))
    rows.extend(["", "## Measurement limits", ""])
    rows.extend(f"- {item}" for item in report["resource_measurement"]["limitations"])
    rows.extend([
        "- Latency and memory values describe this machine and run only; do not use them as cross-platform guarantees or to compare controllers.",
        "- Receipt hashes commit to the complete underlying effect/event records; the report exports statuses and redacted failure classes without host paths or raw error messages.",
        "",
    ])
    return "\n".join(rows)


def validate(path: Path = REPORT, summary_path: Path = SUMMARY) -> dict[str, Any]:
    result = _load_and_validate_report(path)
    report = json.loads(path.read_text(encoding="utf-8"))
    if not summary_path.is_file() or summary_path.read_text(encoding="utf-8") != render_summary(report):
        raise ValueError("human-readable workload summary is missing or stale; regenerate it with --write-summary")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-summary", action="store_true", help="regenerate the Markdown summary from the audited JSON report")
    args = parser.parse_args()
    try:
        report = json.loads(REPORT.read_text(encoding="utf-8"))
        result = _load_and_validate_report(REPORT)
        if args.write_summary:
            SUMMARY.write_text(render_summary(report), encoding="utf-8", newline="\n")
        elif SUMMARY.read_text(encoding="utf-8") != render_summary(report):
            raise ValueError("human-readable workload summary is stale; run with --write-summary")
    except (OSError, ValueError, KeyError, TypeError) as error:
        print("dynamic workload report failed: " + str(error), file=sys.stderr)
        return 1
    print("dynamic workload report: " + json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
