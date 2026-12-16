"""Verify full method/case/variant/seed coverage, provenance and artifact bytes."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
METHODS = {f"M{i:02d}" for i in range(1, 13)}
CASES = {f"C{i:02d}" for i in range(1, 21)}
VARIANTS = {
    "nominal",
    "delayed_observation",
    "duplicate_event",
    "stale_conflict",
    "unavailable_dependency",
    "boundary",
}
EN_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}
ES_NUMBER_WORDS = {
    "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
    "once": 11, "doce": 12,
}


def perfect_method_claim_findings(product_root: Path, perfect_methods: list[str]) -> list[str]:
    """Catch stale prose counts for perfect methods against the audited episode aggregate."""
    expected = len(perfect_methods)
    english_count = r"(?P<count>\d+|" + "|".join(EN_NUMBER_WORDS) + r")"
    spanish_count = r"(?P<count>\d+|" + "|".join(ES_NUMBER_WORDS) + r")"
    patterns = (
        ("en", re.compile(
            english_count + r"\s+methods?\s+(?:solve\s+(?:all|every)|achieve\s+(?:a\s+)?perfect)",
            re.IGNORECASE,
        )),
        ("es", re.compile(
            spanish_count + r"\s+m[eé]todos?\s+(?:que\s+)?(?:resuelven|logran|alcanzan)\s+"
            r"(?:(?:todos?|los?)\s+)?(?:\d[\d.,]*\s+)?(?:episodios|resultados|casos)",
            re.IGNORECASE,
        )),
    )
    candidates = [
        *product_root.glob("manuscripts/**/*.tex"),
        *product_root.glob("notebooks/**/*.ipynb"),
        *product_root.glob("docs/**/*.md"),
    ]
    findings = []
    for path in sorted(candidates):
        text = path.read_text(encoding="utf-8")
        for language, pattern in patterns:
            words = EN_NUMBER_WORDS if language == "en" else ES_NUMBER_WORDS
            for match in pattern.finditer(text):
                raw = match.group("count").casefold()
                observed = int(raw) if raw.isdecimal() else words[raw]
                if observed != expected:
                    findings.append(f"{path.relative_to(product_root)}: says {observed} perfect methods; artifacts show {expected}")
    return findings


def validate(root: Path, required_seeds: int = 10) -> dict:
    if type(required_seeds) is not int or not 1 <= required_seeds <= 10000:
        raise ValueError("required seeds must be 1..10000")
    root = root.resolve()
    index_bytes = (root / "index.json").read_bytes()
    index = json.loads(index_bytes)
    if index.get("schema_version") != 1:
        raise ValueError("unsupported index schema")
    if {m["id"] for m in index["methods"]} != METHODS or {c["id"] for c in index["cases"]} != CASES:
        raise ValueError("method/case registry is incomplete")
    if not index["episodes"]:
        raise ValueError("required complete method/case/variant/seed matrix is missing")
    lineage = json.loads((root / "lineage.json").read_text(encoding="utf-8"))
    signature = hashlib.sha256(json.dumps(lineage, sort_keys=True).encode()).hexdigest()
    provenance = index.get("provenance", {})
    if (
        provenance.get("lineage") != lineage
        or provenance.get("lineage_signature") != signature
        or provenance.get("split") != "test"
        or set(provenance.get("complete_method_ids", [])) != METHODS
    ):
        raise ValueError("canonical lineage binding is incomplete or inconsistent")
    for name in ("source_sha256", "native_source_sha256", "checkpoint_sha256"):
        hashes = lineage.get(name)
        if (
            not isinstance(hashes, dict)
            or not hashes
            or any(not isinstance(v, str) or not re.fullmatch(r"[0-9a-f]{64}", v) for v in hashes.values())
        ):
            raise ValueError("canonical lineage lacks executed source or fitted model digests")
    if not re.fullmatch(r"[0-9a-f]{64}", lineage.get("native_binary", {}).get("sha256", "")):
        raise ValueError("canonical lineage lacks native binary digest")
    required_seed_ids = set(range(40000, 40000 + required_seeds))
    seen, cells, counts, outcomes = set(), Counter(), Counter(), {}
    for entry in index["episodes"]:
        relative = Path(entry["path"])
        path = (root / relative).resolve()
        if relative.is_absolute() or not path.is_relative_to(root):
            raise ValueError("artifact path escapes root")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError("episode digest mismatch: " + entry["run_id"])
        episode = json.loads(raw)
        identity = tuple(episode[k] for k in ("method_id", "case_id", "variant", "seed"))
        if identity in seen or any(
            episode[k] != entry[k] for k in ("run_id", "method_id", "case_id", "variant", "seed", "status")
        ):
            raise ValueError("duplicate cell or episode identity drift")
        if identity[0] not in METHODS or identity[1] not in CASES or identity[2] not in VARIANTS:
            raise ValueError("unexpected matrix dimension")
        if type(identity[3]) is not int or identity[3] not in required_seed_ids:
            raise ValueError("episode does not use the declared held-out seed set")
        if episode["provenance"].get("split") != "test" or not episode.get("provenance", {}).get("truth"):
            raise ValueError("episode lacks held-out truth provenance")
        if episode["provenance"].get("lineage_signature") != signature:
            raise ValueError("episode lineage differs from frozen evaluation source/models")
        receipts = episode["metrics"].get("native_receipts")
        if episode["metrics"].get("task_success") not in {0, 1} or type(receipts) is not int or receipts < 0:
            raise ValueError("episode has invalid success or native receipt evidence")
        # A policy can fail by abstaining or by proposing an inadmissible action.
        # Those observed failures belong in the denominator, including when no
        # native intent was admitted. Never invent a receipt to fill a matrix.
        if receipts == 0 and (
            episode["status"] not in {"failed", "cancelled"}
            or episode["metrics"]["task_success"] != 0
            or any(d.get("status") == "completed_verified" for d in episode["decisions"])
        ):
            raise ValueError("successful effects require native receipt evidence")
        if not episode["decisions"] or not episode["events"]:
            raise ValueError("empty executed trace")
        seen.add(identity)
        cells[identity[:3]] += 1
        counts[identity[0]] += 1
        outcomes.setdefault(identity[:3], []).append(episode["metrics"]["task_success"])
    expected = {(m, c, v) for m in METHODS for c in CASES for v in VARIANTS}
    if set(cells) != expected or any(n != required_seeds for n in cells.values()):
        raise ValueError("required complete method/case/variant/seed matrix is missing")
    aggregates = {a["method_id"]: a for a in index["aggregate_results"]}
    if set(aggregates) != METHODS or any(aggregates[m]["episodes"] != counts[m] for m in METHODS):
        raise ValueError("aggregate episode counts differ from raw trace evidence")
    if required_seeds == 10:
        adequacy = json.loads((root / "benchmark-adequacy.json").read_text(encoding="utf-8"))
        variable = sum(len(set(values)) > 1 for values in outcomes.values())
        successes = Counter()
        variable_by_method = Counter()
        m12_failures = {}
        for (method, _, _), values in outcomes.items():
            successes[method] += sum(values)
        for (method, case, variant), values in outcomes.items():
            variable_by_method[method] += len(set(values)) > 1
            if method == "M12" and sum(values) != len(values):
                m12_failures[(case, variant)] = len(values) - sum(values)
        report_methods = {m["method_id"]: m for m in adequacy.get("methods", [])}
        report_failures = {
            (row["case_id"], row["variant"]): row["failures"]
            for row in adequacy.get("m12_failures", [])
        }
        if (
            adequacy.get("schema_version") != 1
            or adequacy.get("index_sha256") != hashlib.sha256(index_bytes).hexdigest()
            or adequacy.get("episodes_checked") != len(seen)
            or adequacy.get("case_variant_method_cells") != len(outcomes)
            or adequacy.get("seed_variable_cells") != variable
            or set(report_methods) != METHODS
            or any(
                report_methods[m]["successes"] != successes[m]
                or report_methods[m]["seed_variable_case_variant_cells"] != variable_by_method[m]
                for m in METHODS
            )
            or report_failures != m12_failures
            or set(adequacy.get("perfect_methods", []))
            != {m for m in METHODS if successes[m] == counts[m]}
        ):
            raise ValueError("benchmark adequacy audit differs from canonical episodes")
        if root == (ROOT / "data" / "derived").resolve():
            narrative_findings = perfect_method_claim_findings(ROOT, adequacy["perfect_methods"])
            if narrative_findings:
                raise ValueError("perfect-method narrative differs from canonical episodes: " + "; ".join(narrative_findings))
    return {
        "episodes": len(seen),
        "cells": len(cells),
        "methods": len(METHODS),
        "cases": len(CASES),
        "minimum_seeds": min(cells.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT / "data" / "derived")
    parser.add_argument("--seeds", type=int, default=10)
    args = parser.parse_args()
    try:
        print(json.dumps(validate(args.root, args.seeds)))
    except (ValueError, KeyError, OSError) as exc:
        print("Artifact validation failed: " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
