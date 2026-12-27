"""Preregistered dynamic-control test-spec generation with fail-closed release locks.

This module emits randomized *specifications*, not policy outcomes. The caller
must supply independently authored, split-disjoint executable workflow families
and run each spec through the same isolated environment/evaluator for every arm.
"""

from __future__ import annotations

import hashlib
import hmac
import itertools
import json
import math
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]

PROTOCOL_PATH = ROOT / "docs" / "evaluation" / "preregistered-dynamic-control-v1.md"
CONFIG_PATH = ROOT / "docs" / "evaluation" / "preregistration" / "dynamic-control-v1.json"
POWER_RECEIPT_PATH = ROOT / "data" / "derived" / "dynamic-control-v1" / "power-calculation.json"
SPLITS = ("train", "validation", "pilot", "confirmatory_test")
CONDITIONS = {
    "M01",
    "FAST_VALIDATION_WINNER",
    "FULL_REPLAN",
    "APPEND_ONLY",
    "FIXED_REPLAN",
    "PLANFENCE_REFERENCE",
    "M12_OUTCOME_AWARE",
}


@dataclass(frozen=True)
class TestEpisodeSpec:
    family_id: str
    tool_schema_lineage: str
    composition_id: str
    seed: int
    method_order: tuple[str, ...]
    event_timing: str
    outcome_type: str
    dependency_relation: str


def _canonical_digest(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(payload).hexdigest()


def protocol_digest() -> str:
    """Digest both the human preregistration and its machine-readable lock file."""
    return hashlib.sha256(PROTOCOL_PATH.read_bytes() + b"\0" + CONFIG_PATH.read_bytes()).hexdigest()


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _freeze_payload_digest(freeze: Mapping[str, Any]) -> str:
    payload = {key: value for key, value in freeze.items() if key not in {"reviewers", "freeze_sha256"}}
    return _canonical_digest(payload)


def _fetch_github_review(evidence_url: str, expected_freeze_sha256: str) -> dict[str, Any]:
    """Resolve an exact GitHub review permalink to its public review record."""
    if not isinstance(evidence_url, str):
        raise ValueError("review evidence URL must be a string")
    parsed = urlparse(evidence_url)
    match = re.fullmatch(
        r"/fsantibanezleal/CAOS_Neuraxis/pull/(\d+)",
        parsed.path,
    )
    review_match = re.fullmatch(r"pullrequestreview-(\d+)", parsed.fragment)
    if parsed.scheme != "https" or parsed.netloc != "github.com" or parsed.query or not match or not review_match:
        raise ValueError("review evidence must be an exact Neuraxis GitHub pull-request review permalink")
    api_url = (
        "https://api.github.com/repos/fsantibanezleal/CAOS_Neuraxis/pulls/"
        f"{match.group(1)}/reviews/{review_match.group(1)}"
    )
    request = urllib.request.Request(api_url, headers={"Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            record = json.loads(response.read().decode("utf-8"))
    except (OSError, urllib.error.URLError, json.JSONDecodeError) as error:
        raise ValueError("GitHub reviewer evidence could not be fetched and verified") from error
    if not isinstance(record, dict):
        raise ValueError("GitHub reviewer evidence returned an invalid record")
    if f"NXR-DYN-001 freeze sha256:{expected_freeze_sha256}" not in str(record.get("body", "")):
        raise ValueError("GitHub review body does not attest to the exact frozen payload")
    return record


def _validate_registry(registry: list[dict[str, str]]) -> list[dict[str, str]]:
    if not isinstance(registry, list):
        raise ValueError("family registry must be a list")
    family_ids: dict[str, str] = {}
    schema_ids: dict[str, str] = {}
    counts = {split: 0 for split in SPLITS}
    normalized = []
    for row in registry:
        if not isinstance(row, dict) or set(row) != {"split", "family_id", "tool_schema_lineage"}:
            raise ValueError("each family row must declare split, family_id, and tool_schema_lineage")
        split, family_id, schema_id = row["split"], row["family_id"], row["tool_schema_lineage"]
        if split not in counts or not all(isinstance(v, str) and v for v in (family_id, schema_id)):
            raise ValueError("family split and identifiers must be registered nonempty strings")
        if family_id in family_ids:
            raise ValueError("workflow family identifiers must be unique across splits")
        if schema_id in schema_ids:
            raise ValueError("tool-schema lineage must be disjoint across splits")
        family_ids[family_id] = split
        schema_ids[schema_id] = split
        counts[split] += 1
        normalized.append(dict(row))
    if any(counts[split] < 8 for split in SPLITS):
        raise ValueError("each split must contain at least eight independent workflow families")
    if sum(counts.values()) < 32:
        raise ValueError("family registry must contain at least 32 disjoint family/schema lineages")
    return sorted(normalized, key=lambda row: (row["split"], row["family_id"]))


def _validate_freeze(config: Mapping[str, Any], registry: list[dict[str, str]], freeze: Mapping[str, Any], salt: bytes) -> None:
    committed_config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if dict(config) != committed_config:
        raise ValueError("runtime protocol config differs from the committed lock file")
    if config.get("confirmatory_generation_authorized") is not False:
        raise ValueError("the committed protocol lock must remain prospective and immutable")
    if freeze.get("generation_authorized") is not True:
        raise ValueError("confirmatory test generation is locked until the reviewed freeze authorizes it")
    if len(salt) != 32:
        raise ValueError("the held-out randomization salt must contain exactly 32 bytes")
    if freeze.get("protocol_sha256") != protocol_digest():
        raise ValueError("protocol digest differs from the committed preregistration")
    if freeze.get("family_registry_sha256") != _canonical_digest(registry):
        raise ValueError("family registry digest differs from the reviewed freeze")
    source_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if freeze.get("generator_sha256") != source_hash:
        raise ValueError("generator source digest differs from the reviewed freeze")
    if freeze.get("salt_commitment_sha256") != hashlib.sha256(salt).hexdigest():
        raise ValueError("held-out salt does not match its prior commitment")
    methods = freeze.get("method_sha256")
    if not isinstance(methods, dict) or set(methods) != CONDITIONS or any(
        not _valid_digest(value) for value in methods.values()
    ):
        raise ValueError("freeze must bind an exact digest for every registered condition")
    if freeze.get("method_registry_sha256") != _canonical_digest(methods):
        raise ValueError("method digest registry does not match its freeze digest")
    if not _valid_digest(freeze.get("power_calculation_sha256")):
        raise ValueError("sample-size calculation must be frozen before test generation")
    try:
        power_receipt = json.loads(POWER_RECEIPT_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("persisted pilot power-calculation receipt is missing or malformed") from error
    power_plan = power_receipt.get("plan") if isinstance(power_receipt, dict) else None
    receipt_payload = dict(power_receipt) if isinstance(power_receipt, dict) else {}
    receipt_sha256 = receipt_payload.pop("sha256", None)
    baseline_selection = power_receipt.get("validation_selection_sha256") if isinstance(power_receipt, dict) else None
    baseline_id = power_receipt.get("baseline_condition_id") if isinstance(power_receipt, dict) else None
    candidate_id = power_receipt.get("candidate_condition_id") if isinstance(power_receipt, dict) else None
    permitted_baselines = set(config["primary"]["baseline_selection"]["candidate_conditions"])
    if (
        not isinstance(power_plan, dict)
        or power_receipt.get("schema") != "neuraxis.paired-power-receipt.v1"
        or power_receipt.get("plan_sha256") != _canonical_digest(power_plan)
        or receipt_sha256 != _canonical_digest(receipt_payload)
        or receipt_sha256 != freeze.get("power_calculation_sha256")
        or not _valid_digest(power_receipt.get("pilot_evidence_sha256"))
        or power_receipt.get("pilot_evidence_sha256") != freeze.get("pilot_evidence_sha256")
        or baseline_id not in permitted_baselines
        or baseline_id != freeze.get("baseline_condition_id")
        or candidate_id != "M12_OUTCOME_AWARE"
        or candidate_id != freeze.get("candidate_condition_id")
        or not _valid_digest(baseline_selection)
        or baseline_selection != freeze.get("validation_selection_sha256")
    ):
        raise ValueError("freeze must match the persisted planner, pilot evidence, and validation-baseline receipts")
    if freeze.get("compositions_per_family") != freeze.get("power_calculated_compositions_per_family"):
        raise ValueError("sample size must equal the frozen power calculation")
    compositions = freeze.get("compositions_per_family")
    if type(compositions) is not int or compositions < 54 or compositions % 54:
        raise ValueError("frozen sample size must be a positive multiple of 54 per family")
    confirmatory_families = sum(row["split"] == "confirmatory_test" for row in registry)
    if (
        power_plan.get("compositions_per_family") != compositions
        or power_plan.get("heldout_families") != confirmatory_families
        or power_plan.get("conditions") != len(CONDITIONS)
    ):
        raise ValueError("power receipt sample, heldout family count, or condition count differs from freeze")
    if (
        freeze.get("policy_fit_split") != "train"
        or freeze.get("policy_tuning_split") != "validation"
        or freeze.get("sealed_split") != "confirmatory_test"
    ):
        raise ValueError("policy fitting, tuning, and held-out split assignments differ from protocol")
    gpu_hours = freeze.get("estimated_gpu_hours")
    cache_gb = freeze.get("estimated_external_cache_gb")
    run_cap = config.get("run_cap", {})
    if (
        type(gpu_hours) not in (int, float)
        or not math.isfinite(gpu_hours)
        or gpu_hours < 0
        or gpu_hours > run_cap.get("max_gpu_hours", -1)
        or type(cache_gb) not in (int, float)
        or not math.isfinite(cache_gb)
        or cache_gb < 0
        or cache_gb > run_cap.get("max_external_cache_gb", -1)
    ):
        raise ValueError("estimated run resources are missing or exceed the preregistered cap")
    planned_gpu = power_plan.get("estimated_gpu_hours")
    planned_cap = power_plan.get("resource_cap_gpu_hours")
    if (
        type(planned_gpu) not in (int, float)
        or not math.isfinite(planned_gpu)
        or planned_gpu < 0
        or type(planned_cap) not in (int, float)
        or not math.isfinite(planned_cap)
        or planned_cap > run_cap.get("max_gpu_hours", -1)
        or planned_gpu > planned_cap
        or power_plan.get("within_resource_cap") is not True
    ):
        raise ValueError("power receipt is missing a valid planning estimate within the registered GPU cap")
    reviewers = freeze.get("reviewers")
    author = freeze.get("author_id")
    if (
        not isinstance(author, str)
        or not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37})", author)
        or not isinstance(reviewers, list)
        or len(reviewers) < 2
    ):
        raise ValueError("two independent reviewer records are required before generation")
    if (
        not _valid_digest(freeze.get("freeze_sha256"))
        or freeze.get("freeze_sha256") != _freeze_payload_digest(freeze)
        or not isinstance(freeze.get("freeze_commit_sha"), str)
        or not re.fullmatch(r"[0-9a-f]{40}", freeze["freeze_commit_sha"])
    ):
        raise ValueError("reviewed freeze must bind its complete payload and source commit")
    reviewer_ids = set()
    expected_protocol = freeze["protocol_sha256"]
    expected_families = freeze["family_registry_sha256"]
    for reviewer in reviewers:
        if (
            not isinstance(reviewer, dict)
            or reviewer.get("approved") is not True
            or reviewer.get("generation_authorized") is not True
        ):
            raise ValueError("reviewer approval must bind confirmatory-generation authorization")
        reviewer_id = reviewer.get("reviewer_id")
        if (
            not isinstance(reviewer_id, str)
            or not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37})", reviewer_id)
            or reviewer_id.casefold() == author.casefold()
        ):
            raise ValueError("reviewers must be identified separately from the author")
        if reviewer_id.casefold() in reviewer_ids:
            raise ValueError("reviewer identities must be distinct")
        if (
            reviewer.get("freeze_sha256") != freeze["freeze_sha256"]
            or reviewer.get("protocol_sha256") != expected_protocol
            or reviewer.get("family_registry_sha256") != expected_families
            or reviewer.get("method_registry_sha256") != freeze.get("method_registry_sha256")
            or reviewer.get("power_calculation_sha256") != freeze.get("power_calculation_sha256")
            or reviewer.get("pilot_evidence_sha256") != freeze.get("pilot_evidence_sha256")
            or reviewer.get("baseline_condition_id") != freeze.get("baseline_condition_id")
            or reviewer.get("candidate_condition_id") != freeze.get("candidate_condition_id")
            or reviewer.get("validation_selection_sha256") != freeze.get("validation_selection_sha256")
        ):
            raise ValueError("reviewers must approve the exact frozen protocol, methods, families, pilot data, validation-selected baseline, and power calculation")
        record = _fetch_github_review(reviewer.get("evidence_url", ""), freeze["freeze_sha256"])
        login = record.get("user", {}).get("login") if isinstance(record.get("user"), dict) else None
        token = f"NXR-DYN-001 freeze sha256:{freeze['freeze_sha256']}"
        if (
            not isinstance(login, str)
            or login.casefold() != reviewer_id.casefold()
            or record.get("state") != "APPROVED"
            or record.get("commit_id") != freeze["freeze_commit_sha"]
            or not isinstance(record.get("body"), str)
            or token not in record["body"]
        ):
            raise ValueError("GitHub review must be an approval by the named reviewer for the frozen commit and digest")
        reviewer_ids.add(reviewer_id.casefold())


def generate_confirmatory_specs(
    config: Mapping[str, Any],
    family_registry: list[dict[str, str]],
    freeze: Mapping[str, Any],
    *,
    test_salt: bytes,
    compositions_per_family: int,
) -> tuple[TestEpisodeSpec, ...]:
    """Emit deterministic randomized test assignments only after all freeze gates."""
    if type(compositions_per_family) is not int or compositions_per_family < 54 or compositions_per_family % 54:
        raise ValueError("compositions_per_family must be a power-calculation multiple of 54")
    registry = _validate_registry(family_registry)
    _validate_freeze(config, registry, freeze, test_salt)
    if compositions_per_family != freeze.get("compositions_per_family"):
        raise ValueError("requested test size differs from the frozen sample-size calculation")
    factors = config.get("factor_levels", {})
    timing = factors.get("event_timing", [])
    outcomes = factors.get("outcome_type", [])
    relations = factors.get("dependency_relation", [])
    factorial = list(itertools.product(timing, outcomes, relations))
    if len(timing) != 3 or len(outcomes) != 6 or len(relations) != 3 or len(factorial) != 54:
        raise ValueError("the preregistered event intervention factorial must contain exactly 54 cells")

    results = []
    for family in (row for row in registry if row["split"] == "confirmatory_test"):
        for composition in range(compositions_per_family):
            composition_id = f"{family['family_id']}-T{composition:06d}"
            seed_bytes = hmac.new(test_salt, (composition_id + ":seed").encode(), hashlib.sha256).digest()
            seed = int.from_bytes(seed_bytes[:8], "big") & ((1 << 63) - 1)
            block = composition // 54
            position = composition % 54
            ranked = sorted(
                factorial,
                key=lambda cell: hmac.new(
                    test_salt,
                    (family["family_id"] + f":block:{block}:" + json.dumps(cell, separators=(",", ":"))).encode(),
                    hashlib.sha256,
                ).digest(),
            )
            offset = position
            event_timing, outcome_type, dependency_relation = ranked[offset]
            results.append(
                TestEpisodeSpec(
                    family["family_id"],
                    family["tool_schema_lineage"],
                    composition_id,
                    seed,
                    tuple(
                        sorted(
                            CONDITIONS,
                            key=lambda method: hmac.new(
                                test_salt,
                                (composition_id + ":method-order:" + method).encode(),
                                hashlib.sha256,
                            ).digest(),
                        )
                    ),
                    event_timing,
                    outcome_type,
                    dependency_relation,
                )
            )
    identities = [(item.family_id, item.composition_id) for item in results]
    if len(identities) != len(set(identities)):
        raise ValueError("generated confirmatory identities are not unique")
    for family in (row for row in registry if row["split"] == "confirmatory_test"):
        assigned = [row for row in results if row.family_id == family["family_id"]]
        cells = {(row.event_timing, row.outcome_type, row.dependency_relation) for row in assigned[:54]}
        if len(cells) != 54:
            raise ValueError("a held-out family does not cover the complete intervention factorial")
    return tuple(results)
